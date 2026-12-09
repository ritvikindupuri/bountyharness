# Technical Reference

## Scope guard

`ScopeGuard` is the **only** supported path for outbound HTTP from agents and MCP tools. It implements default-deny authorization using:

- Explicit in-scope and out-of-scope assets (domains, wildcards, URLs, IPs, CIDRs)
- IDN/punycode normalization via `idna`
- Per-request scheme allowlists (`http`, `https` by default)
- Required program headers (e.g. `X-Bug-Bounty`)
- Global and per-host rate limits (sliding 60s window)
- Banned test type metadata (DoS, social engineering, etc.)
- DNS resolution checks: resolved A/AAAA must not map to explicitly out-of-scope networks (mitigates rebinding to OOS IPs)
- Redirect chain inspection: each `Location` target is re-validated before the client follows

`ScopedHttpClient` wraps `httpx` with `follow_redirects=False` and manual redirect handling so every hop is checked.

## Workspace layout

```
programs/<name>/
  scope.json       # program scope + rules
  actions.jsonl    # append-only audit log
  findings.json    # hunter + verifier state
  reports/*.md     # drafted reports for verified findings
```

## Agent pipeline

| Phase | Module | Purpose |
|-------|--------|---------|
| recon | `agents/recon.py` | Seeds, optional subfinder/httpx, live probe, JS URL extraction |
| surface | `agents/surface.py` | Common paths, link extraction, endpoint tagging |
| hunt | `agents/hunters/*` | Bug-class specific passive/active candidates |
| verify | `agents/verifier.py` | Re-run HTTP proof; promote/reject |
| report | `agents/reporter.py` | CVSS defaults + markdown export (optional LLM polish) |

External tools (`subfinder`, `httpx`, `nuclei`, `ffuf`) are invoked only when present on `PATH`; otherwise Python fallbacks run.

## LLM providers

| Provider | Env |
|----------|-----|
| OpenAI | `BH_LLM_PROVIDER=openai`, `BH_LLM_API_KEY` or `OPENAI_API_KEY` |
| OpenAI-compatible | `BH_LLM_PROVIDER=openai_compatible`, `BH_LLM_BASE_URL`, optional key |
| Anthropic | `BH_LLM_PROVIDER=anthropic`, `BH_LLM_API_KEY` |
| Ollama | `BH_LLM_PROVIDER=ollama`, `BH_LLM_BASE_URL=http://127.0.0.1:11434` |

LLM calls are **not** proxied through the scope guard (operator-local trust boundary).

## MCP server

`python -m bountyharness.mcp.server` exposes:

- `scope_check_url`, `scope_http_get`
- `action_log_tail`
- `pipeline_run`
- `scope_import_text`, `bountyharness_set_workspace`

Set `BH_WORKSPACE` to a program directory for a default workspace.

## Human approval

`ApprovalGate` classifies intrusive methods/keywords. Intrusive actions require interactive confirmation unless `--yes` or `allow_intrusive_without_approval` in scope rules.

## Demo target

`demo/vulnerable_app.py` is a intentionally vulnerable **local-only** HTTP server for CI and `bountyharness demo`. Never expose it publicly.