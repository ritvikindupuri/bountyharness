"""SSRF hunter (passive parameter detection)."""

from __future__ import annotations

import re
import uuid

from bountyharness.agents.hunters.base import BugHunter
from bountyharness.agents.surface import SurfaceMap
from bountyharness.findings.models import Finding, FindingSeverity, FindingStatus


class SSRFHunter(BugHunter):
    bug_class = "ssrf"

    SSRF_PARAMS = ("url", "uri", "path", "dest", "redirect", "next", "target", "callback")

    def hunt(self, surface: SurfaceMap) -> list[Finding]:
        findings: list[Finding] = []
        for ep in surface.endpoints:
            if "?" not in ep.url:
                continue
            for p in self.SSRF_PARAMS:
                if f"{p}=" in ep.url.lower():
                    findings.append(
                        Finding(
                            id=str(uuid.uuid4()),
                            title=f"SSRF-prone parameter '{p}' on endpoint",
                            bug_class=self.bug_class,
                            severity=FindingSeverity.MEDIUM,
                            status=FindingStatus.CANDIDATE,
                            target_url=ep.url,
                            evidence=f"Parameter {p} may accept URLs",
                            reproduction_steps=[
                                f"Identify parameter {p} at {ep.url}",
                                "Supply an in-scope collaborator URL (per program rules)",
                                "Confirm server-side fetch in logs",
                            ],
                        )
                    )
        return findings