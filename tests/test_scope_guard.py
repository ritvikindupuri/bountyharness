"""Scope guard tests: wildcards, CIDR, redirects, DNS, IDN, ports, schemes."""

from __future__ import annotations

import socket
from unittest.mock import patch

import pytest

from bountyharness.scope.guard import ScopeGuard
from bountyharness.scope.models import AssetKind, BannedTestType, ProgramRules, ProgramScope, ScopeEntry
from bountyharness.scope.matcher import host_matches_entry, to_ascii_host
from bountyharness.scope.parser import parse_scope_text


def _scope(entries: list[tuple[str, bool]], **rules) -> ProgramScope:
    es = [
        ScopeEntry(raw=r, kind=AssetKind.DOMAIN, in_scope=flag) for r, flag in entries
    ]
    return ProgramScope(
        program_name="test",
        entries=es,
        rules=ProgramRules(**rules) if rules else ProgramRules(),
    )


def test_wildcard_in_scope():
    scope = _scope([("*.example.com", True), ("evil.example.com", False)])
    g = ScopeGuard(scope, resolve_dns=False)
    assert g.check_url("https://api.example.com/path").allowed
    assert not g.check_url("https://evil.example.com/").allowed


def test_cidr_in_and_out():
    scope = ProgramScope(
        program_name="t",
        entries=[
            ScopeEntry(raw="10.10.0.0/24", kind=AssetKind.CIDR, in_scope=True),
            ScopeEntry(raw="10.10.0.99", kind=AssetKind.IP, in_scope=False),
        ],
    )
    g = ScopeGuard(scope, resolve_dns=False)
    assert g.connect_host_port("10.10.0.50", 443).allowed


def test_default_deny():
    scope = _scope([("allowed.test", True)])
    g = ScopeGuard(scope, resolve_dns=False)
    assert not g.check_url("https://other.test/").allowed


def test_scheme_and_port():
    scope = ProgramScope(
        program_name="t",
        entries=[ScopeEntry(raw="127.0.0.1", kind=AssetKind.IP, in_scope=True)],
        rules=ProgramRules(allowed_schemes=["http"], required_headers={"X-Researcher": "me"}),
    )
    g = ScopeGuard(scope, resolve_dns=False)
    assert not g.check_url("https://127.0.0.1/").allowed
    assert not g.check_url("http://127.0.0.1/", headers={}).allowed
    assert g.check_url("http://127.0.0.1/", headers={"X-Researcher": "me"}).allowed
    assert g.check_url("http://127.0.0.1:8765/health", headers={"X-Researcher": "me"}).allowed


def test_banned_test_type():
    scope = ProgramScope(
        program_name="t",
        entries=[ScopeEntry(raw="a.test", in_scope=True)],
        rules=ProgramRules(banned_test_types=[BannedTestType.DOS]),
    )
    g = ScopeGuard(scope, resolve_dns=False)
    assert not g.check_url("http://a.test/", test_type=BannedTestType.DOS).allowed


def test_rate_limits():
    scope = ProgramScope(
        program_name="t",
        entries=[ScopeEntry(raw="a.test", in_scope=True)],
        rules=ProgramRules(global_rate_limit_rpm=2, per_host_rate_limit_rpm=2),
    )
    g = ScopeGuard(scope, resolve_dns=False)
    assert g.check_url("http://a.test/1").allowed
    assert g.check_url("http://a.test/2").allowed
    third = g.check_url("http://a.test/3")
    assert not third.allowed
    assert third.violation and third.violation.reason.startswith("rate_limit")


def test_idn_punycode():
    host_unicode = "bücher.example"
    ascii_host = to_ascii_host(host_unicode)
    assert "xn--" in ascii_host
    entry = ScopeEntry(raw=ascii_host, kind=AssetKind.DOMAIN, in_scope=True)
    assert host_matches_entry(ascii_host, entry)


def test_redirect_recheck():
    scope = _scope([("good.test", True), ("bad.test", False)])
    g = ScopeGuard(scope, resolve_dns=False)
    assert g.check_redirect("http://good.test/", "http://good.test/ok").allowed
    assert not g.check_redirect("http://good.test/", "http://bad.test/").allowed


@patch.object(ScopeGuard, "resolve_host_ips", return_value=["93.184.216.34"])
def test_dns_oos_ip_blocked(mock_resolve):
    scope = _scope([("scoped.test", True)])
    g = ScopeGuard(scope, resolve_dns=True)
    # Host in scope but if we mock resolving to an IP explicitly OOS:
    scope.entries.append(ScopeEntry(raw="93.184.216.34", kind=AssetKind.IP, in_scope=False))
    g.reload(scope)
    decision = g.check_url("http://scoped.test/")
    assert not decision.allowed
    assert "out-of-scope" in (decision.violation.detail if decision.violation else "")


def test_parse_hackerone_style():
    text = """
    In scope
    *.hackerone-target.com
    api.hackerone-target.com

    Out of scope
    staging.hackerone-target.com
    """
    scope = parse_scope_text(text)
    ins = [e.raw for e in scope.in_scope_entries()]
    assert "*.hackerone-target.com" in ins
    assert "staging.hackerone-target.com" in [e.raw for e in scope.out_of_scope_entries()]