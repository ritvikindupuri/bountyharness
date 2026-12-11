"""Scope-guarded HTTP client — all outbound HTTP must use this."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from bountyharness.log.action_log import ActionLog, ActionRecord
from bountyharness.scope.guard import ScopeGuard
from bountyharness.scope.models import BannedTestType, ScopeViolation


class ScopeBlockedError(Exception):
    def __init__(self, violation: ScopeViolation):
        self.violation = violation
        super().__init__(violation.reason + ": " + violation.detail)


@dataclass
class ScopedResponse:
    url: str
    status_code: int
    headers: dict[str, str]
    text: str
    allowed: bool = True


class ScopedHttpClient:
    def __init__(
        self,
        guard: ScopeGuard,
        action_log: ActionLog,
        *,
        timeout: float = 30.0,
        default_headers: dict[str, str] | None = None,
        phase: str = "",
        tool: str = "http",
    ):
        self.guard = guard
        self.action_log = action_log
        self.timeout = timeout
        self.default_headers = dict(default_headers or {})
        self.phase = phase
        self.tool = tool

    def _merge_headers(self, headers: dict[str, str] | None) -> dict[str, str]:
        merged = dict(self.default_headers)
        if headers:
            merged.update(headers)
        return merged

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        content: str | bytes | None = None,
        test_type: BannedTestType | str | None = None,
        follow_redirects: bool = True,
        metadata: dict[str, Any] | None = None,
    ) -> ScopedResponse:
        hdrs = self._merge_headers(headers)
        decision = self.guard.check_url(url, headers=hdrs, test_type=test_type)
        if not decision.allowed:
            v = decision.violation or ScopeViolation(reason="blocked", detail=url)
            self.action_log.append(
                ActionRecord(
                    action_type="http_request",
                    tool=self.tool,
                    phase=self.phase,
                    allowed=False,
                    url=url,
                    method=method.upper(),
                    detail=v.detail,
                    metadata=metadata or {},
                    request_headers={k: v for k, v in hdrs.items() if k.lower() != "authorization"},
                )
            )
            raise ScopeBlockedError(v)

        max_redir = self.guard.scope.rules.max_redirects
        current_url = url
        chain: list[str] = []

        with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
            for _ in range(max_redir + 1):
                decision = self.guard.check_url(
                    current_url, headers=hdrs, test_type=test_type
                )
                if not decision.allowed:
                    v = decision.violation or ScopeViolation(reason="blocked", detail=current_url)
                    self.action_log.append(
                        ActionRecord(
                            action_type="http_request",
                            tool=self.tool,
                            phase=self.phase,
                            allowed=False,
                            url=current_url,
                            method=method.upper(),
                            detail=v.detail,
                            metadata=metadata or {},
                        )
                    )
                    raise ScopeBlockedError(v)

                resp = client.request(method.upper(), current_url, headers=hdrs, content=content)
                chain.append(current_url)

                if follow_redirects and resp.is_redirect and resp.headers.get("location"):
                    next_url = httpx.URL(current_url).join(resp.headers["location"])
                    next_str = str(next_url)
                    rd = self.guard.check_redirect(current_url, next_str)
                    if not rd.allowed:
                        v = rd.violation or ScopeViolation(
                            reason="redirect_blocked", detail=next_str
                        )
                        self.action_log.append(
                            ActionRecord(
                                action_type="http_redirect_blocked",
                                tool=self.tool,
                                phase=self.phase,
                                allowed=False,
                                url=next_str,
                                method=method.upper(),
                                detail=v.detail,
                                metadata={"from": current_url, **(metadata or {})},
                            )
                        )
                        raise ScopeBlockedError(v)
                    current_url = next_str
                    continue

                snippet = resp.text[:2000] if resp.text else ""
                self.action_log.append(
                    ActionRecord(
                        action_type="http_request",
                        tool=self.tool,
                        phase=self.phase,
                        allowed=True,
                        url=current_url,
                        method=method.upper(),
                        status_code=resp.status_code,
                        detail=f"redirects={len(chain)-1}",
                        metadata=metadata or {},
                        request_headers={
                            k: v for k, v in hdrs.items() if k.lower() != "authorization"
                        },
                        response_snippet=snippet,
                    )
                )
                return ScopedResponse(
                    url=str(resp.url),
                    status_code=resp.status_code,
                    headers=dict(resp.headers),
                    text=resp.text,
                )

        raise ScopeBlockedError(
            ScopeViolation(reason="too_many_redirects", detail=url)
        )

    def get(self, url: str, **kwargs: Any) -> ScopedResponse:
        return self.request("GET", url, **kwargs)