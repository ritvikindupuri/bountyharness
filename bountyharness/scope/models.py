"""Scope and program rule data models."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class AssetKind(str, Enum):
    DOMAIN = "domain"
    URL = "url"
    CIDR = "cidr"
    WILDCARD = "wildcard"
    IP = "ip"
    OTHER = "other"


class ScopeEntry(BaseModel):
    """Single in-scope or out-of-scope asset."""

    raw: str
    kind: AssetKind = AssetKind.OTHER
    in_scope: bool = True
    note: str = ""


class BannedTestType(str, Enum):
    DOS = "dos"
    SOCIAL_ENGINEERING = "social_engineering"
    PHYSICAL = "physical"
    BRUTE_FORCE_CREDENTIALS = "brute_force_credentials"
    SPAM = "spam"


class ProgramRules(BaseModel):
    """Rate limits, banned tests, and required headers."""

    global_rate_limit_rpm: int = Field(default=60, ge=1)
    per_host_rate_limit_rpm: int = Field(default=30, ge=1)
    banned_test_types: list[BannedTestType] = Field(default_factory=list)
    required_headers: dict[str, str] = Field(default_factory=dict)
    allow_intrusive_without_approval: bool = False
    allowed_schemes: list[str] = Field(default_factory=lambda: ["http", "https"])
    max_redirects: int = Field(default=5, ge=0, le=20)


class ProgramScope(BaseModel):
    """Full program scope + rules."""

    program_name: str = "unnamed"
    entries: list[ScopeEntry] = Field(default_factory=list)
    rules: ProgramRules = Field(default_factory=ProgramRules)
    raw_notes: str = ""

    def in_scope_entries(self) -> list[ScopeEntry]:
        return [e for e in self.entries if e.in_scope]

    def out_of_scope_entries(self) -> list[ScopeEntry]:
        return [e for e in self.entries if not e.in_scope]


class ScopeViolation(BaseModel):
    reason: str
    detail: str = ""
    url: str = ""


class GuardDecision(BaseModel):
    allowed: bool
    violation: ScopeViolation | None = None


class ProgramConfig(BaseModel):
    """On-disk program workspace."""

    program_name: str
    scope: ProgramScope
    workspace_dir: str
    metadata: dict[str, Any] = Field(default_factory=dict)