"""Run recon → surface → hunters → verify → report."""

from __future__ import annotations

import json
from pathlib import Path

from bountyharness.agents.hunters.auth_session import AuthSessionHunter
from bountyharness.agents.hunters.cloud import CloudMisconfigHunter
from bountyharness.agents.hunters.idor import IDORHunter
from bountyharness.agents.hunters.llm_injection import LLMInjectionHunter
from bountyharness.agents.hunters.ssrf import SSRFHunter
from bountyharness.agents.hunters.xss import XSSHunter
from bountyharness.agents.recon import ReconAgent
from bountyharness.agents.reporter import ReportWriter
from bountyharness.agents.surface import SurfaceMapper
from bountyharness.agents.verifier import FindingVerifier
from bountyharness.approval.human import ActionClass, ApprovalGate, ApprovalRequest
from bountyharness.agents.recon import ReconResult
from bountyharness.llm.providers import create_llm
from bountyharness.findings.models import Finding, FindingStatus, ReportDraft
from bountyharness.workspace.program import ProgramWorkspace


HUNTER_TYPES = [
    IDORHunter,
    SSRFHunter,
    XSSHunter,
    AuthSessionHunter,
    CloudMisconfigHunter,
    LLMInjectionHunter,
]


class PipelineResult:
    def __init__(self):
        self.findings: list[Finding] = []
        self.reports: list[ReportDraft] = []


def _save_findings(path: Path, findings: list[Finding]) -> None:
    data = [f.model_dump(mode="json") for f in findings]
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _load_findings(path: Path) -> list[Finding]:
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Finding.model_validate(x) for x in raw]


def run_pipeline(
    ws: ProgramWorkspace,
    phases: list[str] | None = None,
    *,
    approval: ApprovalGate | None = None,
    skip_llm: bool = False,
) -> PipelineResult:
    phases = phases or ["recon", "surface", "hunt", "verify", "report"]
    result = PipelineResult()
    scope = ws.load_scope()
    log = ws.action_log()
    client = ws.http_client(phase="pipeline")

    approval = approval or ApprovalGate(scope)

    recon = None
    surface = None

    if "recon" in phases:
        if not approval.check(
            ApprovalRequest(
                title="Recon phase",
                description="Passive/active host discovery within scope",
                action_class=ActionClass.PASSIVE,
            )
        ):
            return result
        recon = ReconAgent(client, scope, log).run()

    if "surface" in phases:
        if recon is None:
            recon = ReconResult(seeds=[e.raw for e in scope.in_scope_entries()])
        surface = SurfaceMapper(client, log).run(recon)

    candidates: list[Finding] = _load_findings(ws.findings_path)

    if "hunt" in phases:
        if surface is None:
            recon = recon or ReconResult(seeds=[e.raw for e in scope.in_scope_entries()])
            surface = SurfaceMapper(client, log).run(recon)

        for Hunter in HUNTER_TYPES:
            hunter = Hunter(client)
            candidates.extend(hunter.hunt(surface))
        _save_findings(ws.findings_path, candidates)
        result.findings = candidates

    if "verify" in phases:
        verifier = FindingVerifier(client, log)
        updated = []
        for f in candidates:
            updated.append(verifier.verify(f))
        candidates = updated
        _save_findings(ws.findings_path, candidates)
        result.findings = candidates

    if "report" in phases:
        llm = None if skip_llm else create_llm()
        writer = ReportWriter(scope.program_name, llm=llm)
        ws.reports_dir.mkdir(exist_ok=True)
        for f in candidates:
            if f.status != FindingStatus.VERIFIED:
                continue
            draft = writer.draft(f)
            result.reports.append(draft)
            md = writer.render_markdown(draft)
            (ws.reports_dir / f"{f.id}.md").write_text(md, encoding="utf-8")

    return result