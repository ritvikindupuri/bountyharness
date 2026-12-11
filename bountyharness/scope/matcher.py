"""Match hosts/URLs against scope entries."""

from __future__ import annotations

import fnmatch
import ipaddress
import re
from urllib.parse import urlparse

import idna

from bountyharness.scope.models import AssetKind, ScopeEntry


def to_ascii_host(host: str) -> str:
    """Normalize host to punycode ASCII for consistent matching."""
    host = host.strip().lower().rstrip(".")
    if not host:
        return host
    try:
        return idna.encode(host).decode("ascii")
    except (idna.core.IDNAError, UnicodeError):
        return host


def host_from_target(raw: str) -> tuple[str, int | None, str | None]:
    """Return (host, port, scheme) from URL or bare host/CIDR."""
    raw = raw.strip()
    if "://" in raw:
        p = urlparse(raw)
        host = to_ascii_host(p.hostname or "")
        port = p.port
        scheme = (p.scheme or "https").lower()
        return host, port, scheme
    if "/" in raw and _looks_like_cidr(raw):
        return raw, None, None
    if ":" in raw and not raw.startswith("["):
        host_part, _, port_str = raw.rpartition(":")
        if port_str.isdigit():
            return to_ascii_host(host_part), int(port_str), None
    return to_ascii_host(raw), None, None


def _looks_like_cidr(s: str) -> bool:
    try:
        ipaddress.ip_network(s, strict=False)
        return True
    except ValueError:
        return False


def _wildcard_pattern(entry: str) -> str | None:
    e = entry.strip().lower()
    if e.startswith("*."):
        return e[2:]
    if e.startswith("*"):
        return e.lstrip("*")
    return None


def host_matches_entry(host: str, entry: ScopeEntry) -> bool:
    host = to_ascii_host(host)
    raw = entry.raw.strip()
    kind = entry.kind

    if kind == AssetKind.CIDR or (kind == AssetKind.OTHER and "/" in raw):
        try:
            net = ipaddress.ip_network(raw, strict=False)
            try:
                ip = ipaddress.ip_address(host)
                return ip in net
            except ValueError:
                return False
        except ValueError:
            pass

    if kind == AssetKind.IP or re.match(r"^\d{1,3}(\.\d{1,3}){3}$", raw):
        return host == raw.lower()

    if kind in (AssetKind.URL,):
        eh, _, _ = host_from_target(raw)
        if eh and eh == host:
            return True

    domain = raw.lower()
    if "://" in domain:
        eh, _, _ = host_from_target(domain)
        domain = eh

    wc = _wildcard_pattern(domain)
    if wc is not None or entry.kind == AssetKind.WILDCARD:
        base = wc if wc is not None else _wildcard_pattern(raw) or raw.lstrip("*.")
        if host == base:
            return True
        return host.endswith("." + base)

    if domain.startswith("*."):
        base = domain[2:]
        return host == base or host.endswith("." + base)

    return host == domain or fnmatch.fnmatch(host, domain)


def url_path_allowed(url: str, entry: ScopeEntry) -> bool:
    """If scope entry is a full URL, optional path prefix enforcement."""
    if entry.kind != AssetKind.URL or "://" not in entry.raw:
        return True
    p_entry = urlparse(entry.raw)
    p_url = urlparse(url)
    if to_ascii_host(p_entry.hostname or "") != to_ascii_host(p_url.hostname or ""):
        return False
    if p_entry.path and p_entry.path not in ("/", ""):
        return p_url.path.startswith(p_entry.path.rstrip("/") or p_entry.path)
    return True