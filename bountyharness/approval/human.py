"""Human-in-the-loop approval for intrusive actions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable

from bountyharness.scope.models import ProgramScope


class ActionClass(str, Enum):
    PASSIVE = "passive"
    INTRUSIVE = "intrusive"


INTRUSIVE_KEYWORDS = (
    "delete",
    "drop",
    "dos",
    "flood",
    "brute",
    "password spray",
    "exploit",
    "rce",
    "upload",
    "post",
    "put",
    "patch",
)


@dataclass
class ApprovalRequest:
    title: str
    description: str
    action_class: ActionClass
    metadata: dict | None = None


ApprovalCallback = Callable[[ApprovalRequest], bool]


def default_cli_approval(req: ApprovalRequest) -> bool:
    try:
        import typer

        typer.echo(f"\n[approval required] {req.title}")
        typer.echo(req.description)
        return typer.confirm("Allow this action?", default=False)
    except Exception:
        return False


class ApprovalGate:
    def __init__(
        self,
        scope: ProgramScope,
        callback: ApprovalCallback | None = None,
        auto_approve_passive: bool = True,
    ):
        self.scope = scope
        self.callback = callback or default_cli_approval
        self.auto_approve_passive = auto_approve_passive

    def classify(self, method: str, description: str = "") -> ActionClass:
        m = method.upper()
        text = (description + " " + m).lower()
        if m in ("POST", "PUT", "PATCH", "DELETE"):
            return ActionClass.INTRUSIVE
        for kw in INTRUSIVE_KEYWORDS:
            if kw in text:
                return ActionClass.INTRUSIVE
        return ActionClass.PASSIVE

    def requires_approval(self, req: ApprovalRequest) -> bool:
        if self.scope.rules.allow_intrusive_without_approval:
            return False
        return req.action_class == ActionClass.INTRUSIVE

    def check(self, req: ApprovalRequest) -> bool:
        if req.action_class == ActionClass.PASSIVE and self.auto_approve_passive:
            return True
        if not self.requires_approval(req):
            return True
        return self.callback(req)