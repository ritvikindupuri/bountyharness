"""Program workspace on disk."""

from __future__ import annotations

import json
from pathlib import Path

from bountyharness.scope.guard import ScopeGuard
from bountyharness.scope.models import ProgramConfig, ProgramScope
from bountyharness.scope.parser import load_scope_file, parse_scope_json, parse_scope_text
from bountyharness.log.action_log import ActionLog


class ProgramWorkspace:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.scope_path = self.root / "scope.json"
        self.findings_path = self.root / "findings.json"
        self.reports_dir = self.root / "reports"
        self.log_path = self.root / "actions.jsonl"

    @classmethod
    def init(cls, root: Path, scope: ProgramScope) -> ProgramWorkspace:
        root = Path(root)
        root.mkdir(parents=True, exist_ok=True)
        ws = cls(root)
        ws.save_scope(scope)
        (root / "reports").mkdir(exist_ok=True)
        if not ws.findings_path.exists():
            ws.findings_path.write_text("[]", encoding="utf-8")
        return ws

    def save_scope(self, scope: ProgramScope) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.scope_path.write_text(
            json.dumps(
                {
                    "program_name": scope.program_name,
                    "entries": [e.model_dump() for e in scope.entries],
                    "rules": scope.rules.model_dump(),
                    "raw_notes": scope.raw_notes,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def load_scope(self) -> ProgramScope:
        if not self.scope_path.exists():
            raise FileNotFoundError(f"No scope at {self.scope_path}")
        data = json.loads(self.scope_path.read_text(encoding="utf-8"))
        return parse_scope_json(data)

    def guard(self) -> ScopeGuard:
        return ScopeGuard(self.load_scope())

    def action_log(self) -> ActionLog:
        return ActionLog(self.log_path)

    def http_client(self, phase: str = "", tool: str = "http") -> "ScopedHttpClient":
        from bountyharness.network.client import ScopedHttpClient

        scope = self.load_scope()
        headers = dict(scope.rules.required_headers)
        return ScopedHttpClient(
            ScopeGuard(scope),
            self.action_log(),
            default_headers=headers,
            phase=phase,
            tool=tool,
        )

    def config(self) -> ProgramConfig:
        return ProgramConfig(
            program_name=self.load_scope().program_name,
            scope=self.load_scope(),
            workspace_dir=str(self.root.resolve()),
        )


def import_scope_to_workspace(
    workspace: Path,
    *,
    text: str | None = None,
    file: Path | None = None,
    program_name: str | None = None,
) -> ProgramWorkspace:
    if file:
        scope = load_scope_file(file)
    elif text:
        scope = parse_scope_text(text, program_name=program_name or "imported")
    else:
        raise ValueError("Provide text or file")

    if program_name:
        scope.program_name = program_name

    if workspace.exists() and (workspace / "scope.json").exists():
        ws = ProgramWorkspace(workspace)
        ws.save_scope(scope)
        return ws
    return ProgramWorkspace.init(workspace, scope)