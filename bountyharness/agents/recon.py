"""Recon phase: subdomains, live hosts, tech hints, JS endpoints."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bountyharness.log.action_log import ActionLog, ActionRecord
from bountyharness.network.client import ScopedHttpClient
from bountyharness.scope.matcher import host_from_target, to_ascii_host
from bountyharness.scope.models import ProgramScope
from bountyharness.tools import external

JS_URL_RE = re.compile(r"""['"]((/[^'"\s]{3,})|(https?://[^'"\s]+))['"]""")


@dataclass
class ReconResult:
    seeds: list[str] = field(default_factory=list)
    live_hosts: list[str] = field(default_factory=list)
    technologies: list[str] = field(default_factory=list)
    js_endpoints: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _seed_domains(scope: ProgramScope) -> list[str]:
    domains: set[str] = set()
    for e in scope.in_scope_entries():
        host, _, _ = host_from_target(e.raw)
        if host and "/" not in host:
            base = host
            if e.raw.startswith("*."):
                base = e.raw[2:]
            domains.add(to_ascii_host(base))
    return sorted(domains)


class ReconAgent:
    def __init__(self, client: ScopedHttpClient, scope: ProgramScope, log: ActionLog):
        self.client = client
        self.scope = scope
        self.log = log

    def run(self) -> ReconResult:
        result = ReconResult()
        result.seeds = _seed_domains(self.scope)

        for domain in result.seeds:
            subs = external.subfinder(domain)
            if subs:
                result.notes.append(f"subfinder: {len(subs)} hosts for {domain}")
            else:
                subs = [domain, f"www.{domain}"]
                result.notes.append(f"subfinder unavailable; using seeds for {domain}")

            candidates = [f"https://{h}" for h in subs[:50]]
            live = external.httpx_probe(candidates)
            if not live:
                live = []
                for url in candidates:
                    try:
                        r = self.client.get(url, metadata={"phase": "recon"})
                        if r.status_code < 500:
                            live.append(url)
                    except Exception:
                        continue
            result.live_hosts.extend(live)

        seen: set[str] = set()
        for url in result.live_hosts:
            if url in seen:
                continue
            seen.add(url)
            try:
                r = self.client.get(url, metadata={"phase": "recon-fingerprint"})
                srv = r.headers.get("server", "")
                if srv:
                    result.technologies.append(f"{url}: server={srv}")
                for js in self._extract_js_urls(r.text, url):
                    result.js_endpoints.append(js)
            except Exception as exc:
                self.log.append(
                    ActionRecord(
                        action_type="recon_skip",
                        phase="recon",
                        allowed=False,
                        url=url,
                        detail=str(exc),
                    )
                )

        result.live_hosts = list(dict.fromkeys(result.live_hosts))
        result.js_endpoints = list(dict.fromkeys(result.js_endpoints))
        self.log.append(
            ActionRecord(
                action_type="phase_complete",
                phase="recon",
                allowed=True,
                detail=f"live={len(result.live_hosts)} js={len(result.js_endpoints)}",
            )
        )
        return result

    def _extract_js_urls(self, html: str, base: str) -> list[str]:
        found: list[str] = []
        for m in JS_URL_RE.finditer(html or ""):
            path = m.group(1)
            if path.startswith("http"):
                found.append(path)
            else:
                found.append(base.rstrip("/") + path)
        return found