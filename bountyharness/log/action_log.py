"""Append-only JSONL action log for every guarded request/tool call."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class ActionRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    action_type: str
    tool: str = ""
    phase: str = ""
    allowed: bool = True
    url: str = ""
    method: str = ""
    status_code: int | None = None
    detail: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
    request_headers: dict[str, str] = Field(default_factory=dict)
    response_snippet: str = ""


class ActionLog:
    def __init__(self, path: Path | None = None):
        self.path = path
        self._lock = threading.Lock()
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if not self.path.exists():
                self.path.write_text("", encoding="utf-8")

    def append(self, record: ActionRecord) -> ActionRecord:
        line = record.model_dump_json() + "\n"
        with self._lock:
            if self.path:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(line)
        return record

    def read_all(self) -> list[ActionRecord]:
        if not self.path or not self.path.exists():
            return []
        records = []
        with self._lock:
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    records.append(ActionRecord.model_validate_json(line))
        return records

    def export_json(self) -> str:
        return json.dumps([r.model_dump() for r in self.read_all()], indent=2)