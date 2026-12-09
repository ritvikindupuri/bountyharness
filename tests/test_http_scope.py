import pytest
from pytest_httpserver import HTTPServer

from bountyharness.log.action_log import ActionLog
from bountyharness.network.client import ScopedHttpClient, ScopeBlockedError
from bountyharness.scope.guard import ScopeGuard
from bountyharness.scope.models import ProgramScope, ScopeEntry


def test_http_blocked_and_logged(tmp_path):
    scope = ProgramScope(
        program_name="t",
        entries=[
            ScopeEntry(raw="127.0.0.1", in_scope=True),
            ScopeEntry(raw="blocked.example", in_scope=False),
        ],
    )
    guard = ScopeGuard(scope, resolve_dns=False)
    log = ActionLog(tmp_path / "log.jsonl")
    client = ScopedHttpClient(guard, log)

    with pytest.raises(ScopeBlockedError):
        client.get("https://blocked.example/")

    records = log.read_all()
    assert len(records) == 1
    assert records[0].allowed is False


def test_redirect_blocked(httpserver: HTTPServer, tmp_path):
    scope = ProgramScope(
        program_name="t",
        entries=[ScopeEntry(raw="127.0.0.1", in_scope=True)],
    )
    httpserver.expect_request("/start").respond_with_data("ok", status=302, headers={"Location": "https://evil.com/"})
    guard = ScopeGuard(scope, resolve_dns=False)
    log = ActionLog(tmp_path / "log.jsonl")
    client = ScopedHttpClient(guard, log)
    url = httpserver.url_for("/start")

    # Add httpserver host to scope
    host = url.split("//")[1].split("/")[0].split(":")[0]
    scope.entries.append(ScopeEntry(raw=host, in_scope=True))
    guard.reload(scope)

    with pytest.raises(ScopeBlockedError):
        client.get(url)