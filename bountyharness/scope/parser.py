"""Parse scope from text, JSON, or platform-style lists."""

from __future__ import annotations

import ipaddress
import json
import re
from pathlib import Path

from bountyharness.scope.models import AssetKind, ProgramRules, ProgramScope, ScopeEntry

_WILDCARD_RE = re.compile(r"^\*\.(.+)$")
_DOMAIN_RE = re.compile(
    r"^(?:\*\.|[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$"
)
_URL_RE = re.compile(r"^https?://", re.I)
_CIDR_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}/\d{1,2}$")
_IP_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


def _classify_asset(raw: str) -> AssetKind:
    s = raw.strip()
    if _URL_RE.match(s):
        return AssetKind.URL
    if _CIDR_RE.match(s):
        return AssetKind.CIDR
    if _IP_RE.match(s):
        return AssetKind.IP
    if _WILDCARD_RE.match(s) or s.startswith("*."):
        return AssetKind.WILDCARD
    if "." in s and not s.startswith("http"):
        return AssetKind.DOMAIN
    return AssetKind.OTHER


def _normalize_line(line: str) -> str:
    s = line.strip()
    if s.startswith(("•", "-", "* ")):
        s = s.lstrip("•").strip()
        if s.startswith("- "):
            s = s[2:].strip()
    return s


def _entry_from_raw(raw: str, in_scope: bool) -> ScopeEntry | None:
    raw = _normalize_line(raw)
    if not raw or raw.startswith("#"):
        return None
    # Strip markdown links
    m = re.match(r"^\[([^\]]+)\]\([^)]+\)$", raw)
    if m:
        raw = m.group(1)
    kind = _classify_asset(raw)
    return ScopeEntry(raw=raw, kind=kind, in_scope=in_scope)


def parse_scope_text(
    text: str,
    program_name: str = "imported",
    default_in_scope: bool = True,
) -> ProgramScope:
    """Parse newline-separated scope lines (mixed platforms)."""
    entries: list[ScopeEntry] = []
    section_in_scope: bool | None = None

    for line in text.splitlines():
        lower = line.lower().strip()
        if re.search(r"out[- ]of[- ]scope|excluded|not in scope", lower):
            section_in_scope = False
            continue
        if re.search(r"in[- ]scope|included|assets in scope", lower):
            section_in_scope = True
            continue

        in_scope = section_in_scope if section_in_scope is not None else default_in_scope
        if lower.startswith("out of scope:") or lower.startswith("excluded:"):
            in_scope = False
            rest = line.split(":", 1)[-1].strip()
            if rest:
                e = _entry_from_raw(rest, False)
                if e:
                    entries.append(e)
            continue
        if lower.startswith("in scope:") or lower.startswith("included:"):
            in_scope = True
            rest = line.split(":", 1)[-1].strip()
            if rest:
                e = _entry_from_raw(rest, True)
                if e:
                    entries.append(e)
            continue

        e = _entry_from_raw(line, in_scope)
        if e:
            entries.append(e)

    return ProgramScope(program_name=program_name, entries=entries, raw_notes=text[:5000])


def parse_scope_json(data: dict | list) -> ProgramScope:
    """Parse structured JSON scope export."""
    if isinstance(data, dict) and "entries" in data:
        entries: list[ScopeEntry] = []
        for item in data.get("entries", []):
            if isinstance(item, dict):
                kind = item.get("kind", AssetKind.OTHER)
                if isinstance(kind, str):
                    try:
                        kind = AssetKind(kind)
                    except ValueError:
                        kind = _classify_asset(item.get("raw", ""))
                entries.append(
                    ScopeEntry(
                        raw=item.get("raw", ""),
                        kind=kind,
                        in_scope=bool(item.get("in_scope", True)),
                        note=item.get("note", ""),
                    )
                )
        rules_data = data.get("rules") or {}
        rules = ProgramRules(
            **{k: v for k, v in rules_data.items() if k in ProgramRules.model_fields}
        )
        return ProgramScope(
            program_name=data.get("program_name", "json-import"),
            entries=entries,
            rules=rules,
            raw_notes=data.get("raw_notes", ""),
        )

    if isinstance(data, list):
        entries = []
        for item in data:
            if isinstance(item, str):
                e = _entry_from_raw(item, True)
                if e:
                    entries.append(e)
            elif isinstance(item, dict):
                raw = item.get("asset") or item.get("identifier") or item.get("target", "")
                in_scope = item.get("in_scope", item.get("eligible_for_bounty", True))
                if not isinstance(in_scope, bool):
                    in_scope = str(in_scope).lower() not in ("false", "no", "0")
                e = _entry_from_raw(str(raw), in_scope)
                if e:
                    entries.append(e)
        return ProgramScope(program_name="json-import", entries=entries)

    program_name = data.get("program_name") or data.get("name", "json-import")
    entries: list[ScopeEntry] = []
    for key, in_scope_flag in (
        ("in_scope", True),
        ("out_of_scope", False),
        ("inScope", True),
        ("outOfScope", False),
        ("targets", True),
    ):
        block = data.get(key)
        if block is None:
            continue
        if isinstance(block, list):
            flag = in_scope_flag if key in ("in_scope", "out_of_scope", "inScope", "outOfScope") else True
            for item in block:
                if isinstance(item, str):
                    e = _entry_from_raw(item, flag)
                elif isinstance(item, dict):
                    raw = item.get("asset") or item.get("identifier") or str(item)
                    isc = item.get("in_scope", flag)
                    e = _entry_from_raw(str(raw), bool(isc))
                else:
                    continue
                if e:
                    entries.append(e)

    rules_data = data.get("rules") or {}
    rules = ProgramRules(**{k: v for k, v in rules_data.items() if k in ProgramRules.model_fields})

    return ProgramScope(program_name=program_name, entries=entries, rules=rules)


def load_scope_file(path: Path) -> ProgramScope:
    """Load scope from a file (.json, .yaml, .txt, .md)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.suffix.lower()
    if suffix == ".json":
        return parse_scope_json(json.loads(text))
    if suffix in (".yaml", ".yml"):
        import yaml

        return parse_scope_json(yaml.safe_load(text))
    name = path.stem
    return parse_scope_text(text, program_name=name)


def validate_cidr(raw: str) -> bool:
    try:
        ipaddress.ip_network(raw, strict=False)
        return True
    except ValueError:
        return False