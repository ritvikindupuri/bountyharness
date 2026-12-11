"""Reflected XSS candidate hunter."""

from __future__ import annotations

import uuid
from urllib.parse import quote

from bountyharness.agents.hunters.base import BugHunter
from bountyharness.agents.surface import SurfaceMap
from bountyharness.findings.models import Finding, FindingSeverity, FindingStatus

CANARY = "bh7xsscanary"


class XSSHunter(BugHunter):
    bug_class = "xss"

    def hunt(self, surface: SurfaceMap) -> list[Finding]:
        findings: list[Finding] = []
        for ep in surface.endpoints:
            if "?" not in ep.url:
                base = ep.url.rstrip("/")
                test = f"{base}/search?q={quote(CANARY)}"
            else:
                test = ep.url if "q=" in ep.url else f"{ep.url}&q={quote(CANARY)}"
            try:
                r = self.client.get(test, metadata={"hunter": self.bug_class})
                if CANARY in r.text:
                    findings.append(
                        Finding(
                            id=str(uuid.uuid4()),
                            title="Reflected input in response (XSS candidate)",
                            bug_class=self.bug_class,
                            severity=FindingSeverity.MEDIUM,
                            status=FindingStatus.CANDIDATE,
                            target_url=test,
                            evidence=f"Canary echoed in body",
                            request_raw=f"GET {test}",
                            response_raw=r.text[:1500],
                            reproduction_steps=[f"GET {test}", "Observe canary reflected unescaped"],
                        )
                    )
            except Exception:
                continue
        return findings