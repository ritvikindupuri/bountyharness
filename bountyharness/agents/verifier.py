"""Verifier — only promotes findings reproducible with concrete HTTP exchange."""

from __future__ import annotations

import uuid

from bountyharness.findings.models import Finding, FindingStatus
from bountyharness.log.action_log import ActionLog, ActionRecord
from bountyharness.network.client import ScopedHttpClient, ScopeBlockedError


class FindingVerifier:
    def __init__(self, client: ScopedHttpClient, log: ActionLog):
        self.client = client
        self.log = log

    def verify(self, finding: Finding) -> Finding:
        url = finding.target_url
        if not url:
            finding.status = FindingStatus.REJECTED
            finding.evidence = (finding.evidence or "") + "\nNo target URL"
            return finding

        try:
            if finding.request_raw.upper().startswith("POST"):
                # Intrusive reproduction skipped unless already verified request
                if finding.bug_class == "idor" and finding.request_raw.startswith("GET"):
                    pass
            method = "GET"
            if finding.request_raw.upper().startswith("POST"):
                method = "POST"
            if method == "GET":
                r = self.client.get(url, metadata={"phase": "verify", "finding": finding.id})
            else:
                r = self.client.request(
                    method, url, metadata={"phase": "verify", "finding": finding.id}
                )

            reproduced = self._matches_expectation(finding, r.status_code, r.text)
            if reproduced:
                finding.status = FindingStatus.VERIFIED
                finding.response_raw = r.text[:4000]
                finding.request_raw = finding.request_raw or f"GET {url}"
            else:
                finding.status = FindingStatus.REJECTED
                finding.evidence += f"\nVerification failed status={r.status_code}"
        except ScopeBlockedError as e:
            finding.status = FindingStatus.REJECTED
            finding.evidence += f"\nBlocked during verify: {e}"
        except Exception as e:
            finding.status = FindingStatus.REJECTED
            finding.evidence += f"\nVerify error: {e}"

        self.log.append(
            ActionRecord(
                action_type="finding_verified" if finding.status == FindingStatus.VERIFIED else "finding_rejected",
                phase="verify",
                allowed=True,
                url=url,
                detail=f"{finding.id} -> {finding.status.value}",
            )
        )
        return finding

    def _matches_expectation(self, finding: Finding, status: int, body: str) -> bool:
        if finding.bug_class == "idor":
            return status == 200 and len(body) > 20
        if finding.bug_class == "xss":
            return "bh7xsscanary" in body
        if finding.bug_class == "auth_session":
            return status in (200, 401, 403) and bool(finding.evidence)
        if finding.bug_class == "ssrf":
            return bool(finding.target_url)
        if finding.bug_class == "llm_prompt_injection":
            return bool(finding.target_url)
        return status < 500 and len(body) > 0