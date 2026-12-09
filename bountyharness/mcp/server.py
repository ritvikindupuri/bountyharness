"""MCP server exposing scope-checked tools."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from bountyharness.network.client import ScopeBlockedError
from bountyharness.scope.guard import ScopeGuard
from bountyharness.scope.parser import parse_scope_text
from bountyharness.workspace.program import ProgramWorkspace

mcp = FastMCP("BountyHarness")

_workspace: ProgramWorkspace | None = None


def _ws() -> ProgramWorkspace:
    if _workspace is None:
        raise RuntimeError("Set BH_WORKSPACE env or call bountyharness_set_workspace")
    return _workspace


def configure_workspace(path: str | Path) -> None:
    global _workspace
    _workspace = ProgramWorkspace(Path(path))


@mcp.tool()
def bountyharness_set_workspace(path: str) -> str:
    """Point MCP tools at a program workspace directory."""
    configure_workspace(path)
    return f"workspace={path}"


@mcp.tool()
def scope_check_url(url: str) -> dict[str, Any]:
    """Check whether a URL is allowed by the active scope guard."""
    guard = _ws().guard()
    d = guard.check_url(url)
    return {"allowed": d.allowed, "violation": d.violation.model_dump() if d.violation else None}


@mcp.tool()
def scope_http_get(url: str) -> dict[str, Any]:
    """Perform a scope-guarded HTTP GET; logged to action log."""
    client = _ws().http_client(phase="mcp", tool="scope_http_get")
    try:
        r = client.get(url)
        return {
            "allowed": True,
            "status_code": r.status_code,
            "url": r.url,
            "body_snippet": r.text[:2000],
        }
    except ScopeBlockedError as e:
        return {"allowed": False, "error": e.violation.model_dump()}


@mcp.tool()
def scope_import_text(workspace: str, scope_text: str, program_name: str = "mcp-import") -> str:
    """Import scope text into a workspace."""
    from bountyharness.workspace.program import import_scope_to_workspace

    import_scope_to_workspace(Path(workspace), text=scope_text, program_name=program_name)
    configure_workspace(workspace)
    return "ok"


@mcp.tool()
def action_log_tail(workspace: str, limit: int = 50) -> list[dict[str, Any]]:
    """Return the last N action log records."""
    ws = ProgramWorkspace(Path(workspace))
    records = ws.action_log().read_all()
    return [r.model_dump() for r in records[-limit:]]


@mcp.tool()
def pipeline_run(
    workspace: str,
    phases_json: str = '["recon","surface","hunt","verify","report"]',
    skip_llm: bool = True,
) -> dict[str, Any]:
    """Run pipeline phases on workspace."""
    from bountyharness.approval.human import ApprovalGate
    from bountyharness.pipeline.orchestrator import run_pipeline

    configure_workspace(workspace)
    ws = _ws()
    scope = ws.load_scope()
    scope.rules.allow_intrusive_without_approval = False
    gate = ApprovalGate(scope, callback=lambda _: True)
    phases = json.loads(phases_json)
    result = run_pipeline(ws, phases=phases, approval=gate, skip_llm=skip_llm)
    return {
        "findings": len(result.findings),
        "reports": len(result.reports),
        "verified": sum(1 for f in result.findings if f.status.value == "verified"),
    }


def main() -> None:
    import os

    wp = os.environ.get("BH_WORKSPACE")
    if wp:
        configure_workspace(wp)
    mcp.run()


if __name__ == "__main__":
    main()