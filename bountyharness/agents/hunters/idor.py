"""IDOR / access control hunter."""

from __future__ import annotations

import re
import uuid

from bountyharness.agents.hunters.base import BugHunter
from bountyharness.agents.surface import SurfaceMap
from bountyharness.findings.models import Finding, FindingSeverity, FindingStatus


class IDORHunter(BugHunter):
    bug_class = "idor"

    def hunt(self, surface: SurfaceMap) -> list[Finding]:
        findings: list[Finding] = []
        id_pat = re.compile(r"/api/(?:user|profile|order|document)s?/(\d+|[a-f0-9\-]{8,})", re.I)

        for ep in surface.endpoints:
            m = id_pat.search(ep.url)
            if not m:
                continue
            resource_id = m.group(1)
            if resource_id.isdigit():
                alt = "2" if resource_id == "1" else "1"
            else:
                alt = str(uuid.uuid4())
            test_url = ep.url.replace(resource_id, alt, 1)
            try:
                r = self.client.get(test_url, metadata={"hunter": self.bug_class})
                if r.status_code == 200 and len(r.text) > 20:
                    findings.append(
                        Finding(
                            id=str(uuid.uuid4()),
                            title="Potential IDOR — cross-identifier object access",
                            bug_class=self.bug_class,
                            severity=FindingSeverity.HIGH,
                            status=FindingStatus.CANDIDATE,
                            target_url=test_url,
                            evidence=r.text[:500],
                            reproduction_steps=[
                                f"GET {ep.url} as authenticated user",
                                f"GET {test_url} without proper authorization",
                                "Observe 200 with foreign object data",
                            ],
                            request_raw=f"GET {test_url}",
                            response_raw=r.text[:2000],
                        )
                    )
            except Exception:
                continue
        return findings