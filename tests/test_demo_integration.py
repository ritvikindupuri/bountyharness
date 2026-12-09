"""Integration test against local demo app."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def demo_server():
    proc = subprocess.Popen(
        [sys.executable, "-m", "demo.vulnerable_app", "--port", "18765"],
        cwd=str(ROOT),
    )
    time.sleep(1)
    yield proc
    proc.terminate()
    proc.wait(timeout=5)


def test_demo_pipeline(demo_server, tmp_path):
    from bountyharness.workspace.program import import_scope_to_workspace
    from bountyharness.pipeline.orchestrator import run_pipeline

    scope_text = """
    In scope
    http://127.0.0.1:18765/
    127.0.0.1

    Out of scope
    evil.example.com
    """
    ws = import_scope_to_workspace(tmp_path / "prog", text=scope_text, program_name="demo")
    scope = ws.load_scope()
    scope.rules.required_headers = {}
    scope.rules.global_rate_limit_rpm = 1000
    scope.rules.per_host_rate_limit_rpm = 1000
    ws.save_scope(scope)

    from bountyharness.network.client import ScopeBlockedError

    client = ws.http_client()
    with pytest.raises(ScopeBlockedError):
        client.get("https://evil.example.com/")

    run_pipeline(ws, phases=["surface", "hunt", "verify", "report"], skip_llm=True)
    findings = json.loads(ws.findings_path.read_text())
    assert any(f["status"] == "verified" for f in findings)
    assert list(ws.reports_dir.glob("*.md"))
    assert ws.action_log().read_all()