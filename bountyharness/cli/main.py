"""BountyHarness CLI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from bountyharness import __version__
from bountyharness.findings.models import Finding
from bountyharness.pipeline.orchestrator import run_pipeline
from bountyharness.scope.parser import load_scope_file, parse_scope_text
from bountyharness.workspace.program import ProgramWorkspace, import_scope_to_workspace

app = typer.Typer(
    name="bountyharness",
    help="Scope-guarded agentic harness for bug bounty hunters",
    no_args_is_help=True,
)
console = Console()


@app.command()
def version() -> None:
    """Print version."""
    console.print(f"bountyharness {__version__}")


@app.command("init")
def init_program(
    name: str = typer.Argument(..., help="Program / workspace name"),
    directory: Optional[Path] = typer.Option(None, "--dir", "-d", help="Workspace directory"),
) -> None:
    """Initialize a new program workspace."""
    root = directory or Path("programs") / name
    scope_text = f"""# In scope
{name}.example.com
*.{name}.example.com

# Out of scope
out-of-scope.example.com
"""
    ws = import_scope_to_workspace(root, text=scope_text, program_name=name)
    console.print(f"[green]Initialized workspace at[/green] {ws.root.resolve()}")


@app.command("import-scope")
def import_scope(
    workspace: Path = typer.Argument(..., help="Workspace path"),
    file: Optional[Path] = typer.Option(None, "--file", "-f"),
    text: Optional[str] = typer.Option(None, "--text", "-t"),
) -> None:
    """Import or update scope from file or pasted text."""
    if not file and not text:
        raise typer.BadParameter("Provide --file or --text")
    ws = import_scope_to_workspace(
        workspace, file=file, text=text, program_name=workspace.name
    )
    scope = ws.load_scope()
    console.print(
        f"Imported {len(scope.entries)} scope entries for [bold]{scope.program_name}[/bold]"
    )


@app.command("show-scope")
def show_scope(workspace: Path = typer.Argument(...)) -> None:
    ws = ProgramWorkspace(workspace)
    scope = ws.load_scope()
    table = Table(title=f"Scope: {scope.program_name}")
    table.add_column("Asset")
    table.add_column("Kind")
    table.add_column("In scope")
    for e in scope.entries:
        table.add_row(e.raw, e.kind.value, "yes" if e.in_scope else "no")
    console.print(table)


@app.command("run")
def run_cmd(
    workspace: Path = typer.Argument(...),
    phase: Optional[list[str]] = typer.Option(
        None,
        "--phase",
        "-p",
        help="Phases: recon, surface, hunt, verify, report",
    ),
    yes: bool = typer.Option(False, "--yes", help="Auto-approve intrusive actions"),
    skip_llm: bool = typer.Option(False, "--skip-llm", help="Do not call LLM for reports"),
) -> None:
    """Run pipeline phases."""
    from bountyharness.approval.human import ApprovalGate

    ws = ProgramWorkspace(workspace)
    scope = ws.load_scope()

    def auto(_):
        return True

    gate = ApprovalGate(
        scope,
        callback=auto if yes else None,
    )
    if yes:
        scope.rules.allow_intrusive_without_approval = True
        ws.save_scope(scope)

    result = run_pipeline(ws, phases=phase, approval=gate, skip_llm=skip_llm)
    console.print(
        f"Done. findings={len(result.findings)} reports={len(result.reports)}"
    )


@app.command("findings")
def findings_cmd(
    workspace: Path = typer.Argument(...),
    verified_only: bool = typer.Option(False, "--verified"),
) -> None:
    ws = ProgramWorkspace(workspace)
    raw = json.loads(ws.findings_path.read_text(encoding="utf-8"))
    items = [Finding.model_validate(x) for x in raw]
    if verified_only:
        items = [f for f in items if f.status.value == "verified"]
    table = Table(title="Findings")
    table.add_column("ID")
    table.add_column("Title")
    table.add_column("Class")
    table.add_column("Status")
    for f in items:
        table.add_row(f.id[:8], f.title[:40], f.bug_class, f.status.value)
    console.print(table)


@app.command("export-report")
def export_report(
    workspace: Path = typer.Argument(...),
    finding_id: str = typer.Argument(...),
    output: Optional[Path] = typer.Option(None, "-o"),
) -> None:
    ws = ProgramWorkspace(workspace)
    report_path = ws.reports_dir / f"{finding_id}.md"
    if not report_path.exists():
        matches = list(ws.reports_dir.glob(f"*{finding_id}*.md"))
        if matches:
            report_path = matches[0]
        else:
            raise typer.Exit(code=1)
    text = report_path.read_text(encoding="utf-8")
    if output:
        output.write_text(text, encoding="utf-8")
        console.print(f"Wrote {output}")
    else:
        console.print(text)


@app.command("probe")
def probe_url(
    workspace: Path = typer.Argument(...),
    url: str = typer.Argument(...),
) -> None:
    """Test a single URL through the scope guard (for debugging)."""
    ws = ProgramWorkspace(workspace)
    guard = ws.guard()
    d = guard.check_url(url)
    if d.allowed:
        console.print("[green]ALLOWED[/green]")
    else:
        console.print(f"[red]BLOCKED[/red] {d.violation}")


@app.command("demo")
def demo_e2e(
    port: int = typer.Option(8765, "--port"),
    workspace: Path = typer.Option(Path("programs/demo-local"), "--workspace"),
) -> None:
    """Run bundled vulnerable demo: scope block + verified finding + report."""
    import subprocess
    import sys
    import time

    demo_scope = f"""In scope
127.0.0.1
http://127.0.0.1:{port}/

Out of scope
https://evil.example.com/
example.com
"""
    ws = import_scope_to_workspace(workspace, text=demo_scope, program_name="demo-local")
    scope = ws.load_scope()
    scope.rules.required_headers = {"X-Bug-Bounty": "bountyharness-demo"}
    scope.rules.global_rate_limit_rpm = 600
    scope.rules.per_host_rate_limit_rpm = 300
    ws.save_scope(scope)

    proc = subprocess.Popen(
        [sys.executable, "-m", "demo.vulnerable_app", "--port", str(port)],
        cwd=str(Path(__file__).resolve().parents[2]),
    )
    time.sleep(1.5)
    try:
        client = ws.http_client(phase="demo")
        # Out of scope block
        from bountyharness.network.client import ScopeBlockedError

        try:
            client.get("https://evil.example.com/")
            console.print("[red]FAIL: evil request should be blocked[/red]")
        except ScopeBlockedError:
            console.print("[green]Scope blocked out-of-scope host[/green]")

        run_pipeline(ws, phases=["surface", "hunt", "verify", "report"], skip_llm=True)
        findings = json.loads(ws.findings_path.read_text(encoding="utf-8"))
        verified = [f for f in findings if f.get("status") == "verified"]
        if verified:
            console.print(f"[green]Verified finding:[/green] {verified[0].get('title')}")
        reports = list(ws.reports_dir.glob("*.md"))
        if reports:
            console.print(f"[green]Report drafted:[/green] {reports[0]}")
        else:
            console.print("[yellow]No report yet — check findings[/yellow]")
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def main() -> None:
    app()


if __name__ == "__main__":
    main()