"""Cloud misconfiguration hints."""

from __future__ import annotations

import uuid

from bountyharness.agents.hunters.base import BugHunter
from bountyharness.agents.surface import SurfaceMap
from bountyharness.findings.models import Finding, FindingSeverity, FindingStatus

CLOUD_PATHS = (
    "/.env",
    "/storage.googleapis.com",
    "/latest/meta-data/",
)


class CloudMisconfigHunter(BugHunter):
    bug_class = "cloud_misconfig"

    def hunt(self, surface: SurfaceMap) -> list[Finding]:
        findings: list[Finding] = []
        for ep in surface.endpoints:
            for marker in CLOUD_PATHS:
                if marker in ep.url:
                    findings.append(
                        Finding(
                            id=str(uuid.uuid4()),
                            title="Cloud/metadata path exposed",
                            bug_class=self.bug_class,
                            severity=FindingSeverity.HIGH,
                            status=FindingStatus.CANDIDATE,
                            target_url=ep.url,
                            evidence=marker,
                        )
                    )
        return findings