"""Attack surface mapping from recon output."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bountyharness.agents.recon import ReconResult
from bountyharness.log.action_log import ActionLog, ActionRecord
from bountyharness.network.client import ScopedHttpClient

HREF_RE = re.compile(r"""href=['"]([^'"]+)['"]""", re.I)


@dataclass
class SurfaceEndpoint:
    url: str
    methods: list[str] = field(default_factory=lambda: ["GET"])
    tags: list[str] = field(default_factory=list)


@dataclass
class SurfaceMap:
    endpoints: list[SurfaceEndpoint] = field(default_factory=list)


COMMON_PATHS = (
    "/",
    "/api",
    "/api/v1",
    "/login",
    "/admin",
    "/health",
    "/docs",
    "/swagger",
    "/.well-known/",
)


class SurfaceMapper:
    def __init__(self, client: ScopedHttpClient, log: ActionLog):
        self.client = client
        self.log = log

    def run(self, recon: ReconResult) -> SurfaceMap:
        sm = SurfaceMap()
        bases: list[str] = list(recon.live_hosts)
        for seed in recon.seeds:
            if "://" in seed:
                bases.append(seed.rstrip("/"))
            elif seed and seed not in bases:
                bases.append(f"http://{seed}")

        for base in bases[:10]:
            base = base.rstrip("/")
            for path in COMMON_PATHS:
                url = base + path
                try:
                    r = self.client.get(url, metadata={"phase": "surface"})
                    tags = []
                    if "json" in r.headers.get("content-type", ""):
                        tags.append("api")
                    if r.status_code in (401, 403):
                        tags.append("auth-gated")
                    if r.status_code == 200:
                        tags.append("reachable")
                    sm.endpoints.append(
                        SurfaceEndpoint(url=url, tags=tags)
                    )
                    if path == "/" and r.status_code == 200:
                        for href in HREF_RE.findall(r.text):
                            if href.startswith("/"):
                                linked = base + href
                                sm.endpoints.append(
                                    SurfaceEndpoint(url=linked, tags=["link"])
                                )
                except Exception:
                    continue

            for js in recon.js_endpoints:
                if js.startswith(base):
                    sm.endpoints.append(SurfaceEndpoint(url=js, tags=["js"]))

        self.log.append(
            ActionRecord(
                action_type="phase_complete",
                phase="surface",
                allowed=True,
                detail=f"endpoints={len(sm.endpoints)}",
            )
        )
        return sm