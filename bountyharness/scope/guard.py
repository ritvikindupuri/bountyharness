"""Default-deny scope enforcement for all outbound network actions."""

from __future__ import annotations

import ipaddress
import socket
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlparse

from bountyharness.scope.matcher import host_from_target, host_matches_entry, to_ascii_host, url_path_allowed
from bountyharness.scope.models import (
    BannedTestType,
    GuardDecision,
    ProgramScope,
    ScopeViolation,
)


@dataclass
class RateLimitState:
    global_timestamps: list[float] = field(default_factory=list)
    per_host_timestamps: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))

    def prune(self, host: str, window: float = 60.0) -> None:
        now = time.monotonic()
        self.global_timestamps = [t for t in self.global_timestamps if now - t < window]
        self.per_host_timestamps[host] = [
            t for t in self.per_host_timestamps[host] if now - t < window
        ]

    def record(self, host: str) -> None:
        now = time.monotonic()
        self.global_timestamps.append(now)
        self.per_host_timestamps[host].append(now)


class ScopeGuard:
    """
    Single enforcement layer: DNS, connection targets, redirects, schemes, ports,
    rate limits, required headers, and banned test metadata.
    """

    def __init__(self, scope: ProgramScope, *, resolve_dns: bool = True):
        self.scope = scope
        self.resolve_dns = resolve_dns
        self._rate = RateLimitState()
        self._dns_cache: dict[str, tuple[float, list[str]]] = {}
        self._dns_cache_ttl = 30.0

    def reload(self, scope: ProgramScope) -> None:
        self.scope = scope
        self._dns_cache.clear()

    def _in_scope_host(self, host: str) -> bool:
        host = to_ascii_host(host)
        if not host:
            return False

        for entry in self.scope.out_of_scope_entries():
            if host_matches_entry(host, entry):
                return False

        for entry in self.scope.in_scope_entries():
            if host_matches_entry(host, entry):
                return True

        return False

    def resolve_host_ips(self, host: str) -> list[str]:
        host = to_ascii_host(host)
        now = time.monotonic()
        cached = self._dns_cache.get(host)
        if cached and now - cached[0] < self._dns_cache_ttl:
            return cached[1]

        ips: list[str] = []
        try:
            for family, _, _, _, sockaddr in socket.getaddrinfo(
                host, None, type=socket.SOCK_STREAM
            ):
                if family == socket.AF_INET:
                    ips.append(sockaddr[0])
                elif family == socket.AF_INET6:
                    ips.append(sockaddr[0])
        except socket.gaierror:
            ips = []

        ips = list(dict.fromkeys(ips))
        self._dns_cache[host] = (now, ips)
        return ips

    def _ip_allowed(self, ip_str: str) -> bool:
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            return False

        for entry in self.scope.out_of_scope_entries():
            if entry.kind.value == "cidr" or "/" in entry.raw:
                try:
                    if ip in ipaddress.ip_network(entry.raw, strict=False):
                        return False
                except ValueError:
                    continue
            if entry.raw == ip_str:
                return False

        for entry in self.scope.in_scope_entries():
            if entry.kind.value == "cidr" or "/" in entry.raw:
                try:
                    if ip in ipaddress.ip_network(entry.raw, strict=False):
                        return True
                except ValueError:
                    continue
            if entry.raw == ip_str:
                return True

        # If host-based scope matched earlier, IPs from that host are OK when host was in scope
        return False

    def check_dns_for_host(self, host: str) -> GuardDecision:
        if not self._in_scope_host(host):
            return GuardDecision(
                allowed=False,
                violation=ScopeViolation(
                    reason="host_out_of_scope",
                    detail=f"Host {host} is not in scope",
                ),
            )

        if not self.resolve_dns:
            return GuardDecision(allowed=True)

        ips = self.resolve_host_ips(host)
        if not ips:
            return GuardDecision(
                allowed=False,
                violation=ScopeViolation(
                    reason="dns_resolution_failed",
                    detail=f"Could not resolve {host}",
                ),
            )

        for ip in ips:
            if not self._ip_in_scope_via_cidr_or_explicit(ip, host):
                return GuardDecision(
                    allowed=False,
                    violation=ScopeViolation(
                        reason="dns_rebinding_or_oos_ip",
                        detail=f"Host {host} resolves to out-of-scope IP {ip}",
                    ),
                )

        return GuardDecision(allowed=True)

    def _ip_in_scope_via_cidr_or_explicit(self, ip_str: str, host: str) -> bool:
        for entry in self.scope.out_of_scope_entries():
            raw = entry.raw
            if "/" in raw:
                try:
                    if ipaddress.ip_address(ip_str) in ipaddress.ip_network(raw, strict=False):
                        return False
                except ValueError:
                    pass
            elif raw == ip_str:
                return False

        for entry in self.scope.in_scope_entries():
            raw = entry.raw
            if "/" in raw:
                try:
                    if ipaddress.ip_address(ip_str) in ipaddress.ip_network(raw, strict=False):
                        return True
                except ValueError:
                    pass
            elif raw == ip_str:
                return True

        # Host was in scope by domain — allow its resolved IPs unless blocked above
        if self._in_scope_host(host):
            return True
        return self._ip_allowed(ip_str)

    def check_rate_limits(self, host: str) -> GuardDecision:
        rules = self.scope.rules
        self._rate.prune(host)
        g = len(self._rate.global_timestamps)
        h = len(self._rate.per_host_timestamps.get(host, []))
        if g >= rules.global_rate_limit_rpm:
            return GuardDecision(
                allowed=False,
                violation=ScopeViolation(reason="rate_limit_global", detail="Global RPM exceeded"),
            )
        if h >= rules.per_host_rate_limit_rpm:
            return GuardDecision(
                allowed=False,
                violation=ScopeViolation(
                    reason="rate_limit_per_host", detail=f"Per-host RPM exceeded for {host}"
                ),
            )
        return GuardDecision(allowed=True)

    def record_request(self, host: str) -> None:
        self._rate.record(host)

    def check_headers(self, headers: dict[str, str]) -> GuardDecision:
        lower = {k.lower(): v for k, v in headers.items()}
        for name, value in self.scope.rules.required_headers.items():
            if lower.get(name.lower()) != value:
                return GuardDecision(
                    allowed=False,
                    violation=ScopeViolation(
                        reason="missing_required_header",
                        detail=f"Required header {name} not set correctly",
                    ),
                )
        return GuardDecision(allowed=True)

    def check_banned_test(self, test_type: BannedTestType | str | None) -> GuardDecision:
        if test_type is None:
            return GuardDecision(allowed=True)
        if isinstance(test_type, str):
            try:
                test_type = BannedTestType(test_type)
            except ValueError:
                return GuardDecision(allowed=True)
        if test_type in self.scope.rules.banned_test_types:
            return GuardDecision(
                allowed=False,
                violation=ScopeViolation(
                    reason="banned_test_type",
                    detail=f"Test type {test_type.value} is banned by program rules",
                ),
            )
        return GuardDecision(allowed=True)

    def check_url(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        test_type: BannedTestType | str | None = None,
        skip_rate_limit_record: bool = False,
    ) -> GuardDecision:
        headers = headers or {}
        banned = self.check_banned_test(test_type)
        if not banned.allowed:
            return banned

        hdr = self.check_headers(headers)
        if not hdr.allowed:
            return hdr

        try:
            parsed = urlparse(url)
        except Exception:
            return GuardDecision(
                allowed=False,
                violation=ScopeViolation(reason="invalid_url", detail=url),
            )

        scheme = (parsed.scheme or "").lower()
        if scheme not in self.scope.rules.allowed_schemes:
            return GuardDecision(
                allowed=False,
                violation=ScopeViolation(
                    reason="scheme_not_allowed",
                    detail=f"Scheme {scheme} not in {self.scope.rules.allowed_schemes}",
                ),
            )

        host = to_ascii_host(parsed.hostname or "")
        if not host:
            return GuardDecision(
                allowed=False,
                violation=ScopeViolation(reason="missing_host", detail=url),
            )

        if not self._host_matches_any_in_scope_url(url, host):
            if not self._in_scope_host(host):
                return GuardDecision(
                    allowed=False,
                    violation=ScopeViolation(
                        reason="host_out_of_scope",
                        detail=f"Host {host} not in scope",
                        url=url,
                    ),
                )

        matching = False
        for entry in self.scope.in_scope_entries():
            if host_matches_entry(host, entry) and url_path_allowed(url, entry):
                matching = True
                break
        if not matching and not self._in_scope_host(host):
            return GuardDecision(
                allowed=False,
                violation=ScopeViolation(reason="not_in_scope", detail=url, url=url),
            )

        for entry in self.scope.out_of_scope_entries():
            if host_matches_entry(host, entry):
                return GuardDecision(
                    allowed=False,
                    violation=ScopeViolation(reason="explicitly_out_of_scope", detail=host, url=url),
                )

        dns = self.check_dns_for_host(host)
        if not dns.allowed:
            dns.violation = dns.violation or ScopeViolation(reason="dns", detail=host, url=url)
            if dns.violation:
                dns.violation.url = url
            return dns

        rl = self.check_rate_limits(host)
        if not rl.allowed:
            rl.violation = rl.violation or ScopeViolation(reason="rate_limit", url=url)
            if rl.violation:
                rl.violation.url = url
            return rl

        if not skip_rate_limit_record:
            self.record_request(host)

        return GuardDecision(allowed=True)

    def _host_matches_any_in_scope_url(self, url: str, host: str) -> bool:
        for entry in self.scope.in_scope_entries():
            if entry.kind.value == "url" and host_matches_entry(host, entry):
                return url_path_allowed(url, entry)
        return False

    def check_redirect(self, from_url: str, to_url: str) -> GuardDecision:
        """Each redirect target must pass full URL checks (DNS included)."""
        decision = self.check_url(to_url, skip_rate_limit_record=True)
        if not decision.allowed:
            if decision.violation:
                decision.violation.detail = (
                    f"Redirect from {from_url} to blocked target: {decision.violation.detail}"
                )
            return decision
        return GuardDecision(allowed=True)

    def connect_host_port(self, host: str, port: int) -> GuardDecision:
        host = to_ascii_host(host)
        url = f"http://{host}:{port}/"
        return self.check_url(url, skip_rate_limit_record=False)