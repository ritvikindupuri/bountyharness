from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class FindingSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "informational"


class FindingStatus(str, Enum):
    CANDIDATE = "candidate"
    VERIFIED = "verified"
    REJECTED = "rejected"
    REPORTED = "reported"


class Finding(BaseModel):
    id: str
    title: str
    bug_class: str
    severity: FindingSeverity = FindingSeverity.MEDIUM
    status: FindingStatus = FindingStatus.CANDIDATE
    target_url: str = ""
    evidence: str = ""
    reproduction_steps: list[str] = Field(default_factory=list)
    request_raw: str = ""
    response_raw: str = ""
    cvss_vector: str = ""
    cvss_score: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReportDraft(BaseModel):
    program_name: str
    title: str
    severity: str
    cvss_score: float | None
    cvss_vector: str
    summary: str
    steps_to_reproduce: list[str]
    impact: str
    remediation: str
    finding_id: str