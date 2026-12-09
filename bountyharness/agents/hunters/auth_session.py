"""Auth/session misconfiguration signals."""

from __future__ import annotations

import uuid

from bountyharness.agents.hunters.base import BugHunter
from bountyharness.agents.surface import SurfaceMap
from bountyharness.findings.models import Finding, FindingSeverity, FindingStatus


class AuthSessionHunter(BugHunter):
    bug_class = "auth_session"

    def hunt(self, surface: SurfaceMap) -> list[Finding]:
        findings: list[Finding] = []
        for ep in surface.endpoints:
            if "/login" not in ep.url and "/admin" not in ep.url:
                continue
            try:
                r = self.client.get(ep.url, metadata={"hunter": self.bug_class})
                set_cookie = r.headers.get("set-cookie", "")
                issues = []
                if set_cookie and "httponly" not in set_cookie.lower():
                    issues.append("Missing HttpOnly on session cookie")
                if set_cookie and "secure" not in set_cookie.lower():
                    issues.append("Missing Secure flag on session cookie")
                if r.status_code == 200 and "/admin" in ep.url and "login" not in r.text.lower():
                    issues.append("Admin path returns 200 without obvious login gate")
                if issues:
                    findings.append(
                        Finding(
                            id=str(uuid.uuid4()),
                            title="Session or auth weakness",
                            bug_class=self.bug_class,
                            severity=FindingSeverity.MEDIUM,
                            status=FindingStatus.CANDIDATE,
                            target_url=ep.url,
                            evidence="; ".join(issues),
                            reproduction_steps=[f"GET {ep.url}", "Review Set-Cookie and body"],
                            request_raw=f"GET {ep.url}",
                            response_raw=r.text[:1000],
                        )
                    )
            except Exception:
                continue
        return findings