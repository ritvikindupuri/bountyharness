<p align="center">
  <img src="docs/assets/logo.svg" alt="BountyHarness logo" width="120" height="120" />
</p>

# BountyHarness

**Scope-guarded agentic harness for independent bug bounty hunters.**

BountyHarness helps you run structured recon, attack-surface mapping, bug-class hunting agents, reproduction-based verification, and platform-ready report drafting — with a **default-deny scope enforcement layer** on every outbound request. Bring your own LLM key (OpenAI-compatible APIs, Anthropic, or local Ollama) and run on your machine or in Docker. Built for programs on HackerOne, Bugcrowd, Intigriti, and GenAI/0DIN-style engagements.

## Key features

- **Scope guard (default-deny)** — Import HackerOne/Bugcrowd-style scope; block hosts, wildcards, CIDRs, redirects, and DNS results outside scope.
- **Append-only action log** — JSONL audit trail of every guarded HTTP call and tool invocation.
- **Agent pipeline** — Recon → surface map → hunters (IDOR, SSRF, XSS, auth/session, cloud, LLM prompt injection) → verifier → reporter.
- **Human in the loop** — Intrusive actions require approval by default (`--yes` to override).
- **CLI + MCP** — Same scope-checked tools from the terminal or an MCP-compatible client.
- **Optional offensive toolchain** — Uses `subfinder`, `httpx`, `nuclei`, `ffuf` when installed; graceful Python fallbacks otherwise.
- **Docker** — Reproducible image and compose stack; secrets via environment variables only.

## System architecture

<p align="center">
  <img src="docs/architecture.png" alt="BountyHarness system architecture" width="1200" />
  <br />
  <em>Figure 1 — BountyHarness data and control flow</em>
</p>

### Flow (matches numbered arrows)

1. **Hunter** imports program scope into the **Scope Guard** (paste, file, or JSON).
2. **Hunter** triggers work through the **Approval** gate (intrusive actions need explicit allow).
3. Approved run starts at **Recon** inside the Docker-packaged harness.
4. **Recon** passes discovered seeds to **Surface Map**.
5. **Surface Map** feeds endpoint inventory to **Bug Hunters**.
6. **Bug Hunters** pass candidate findings to the **Verifier**.
7. Every guarded action is appended to the **Action Log** (audit rail).
8. All agent HTTP/tool traffic routes through **Scope Guard** before leaving the harness.
9. **Scope Guard** forwards **allowed** requests to the **in-scope target**.
10. **Scope Guard** **blocks** out-of-scope or policy-violating requests (default-deny).
11. **Verifier** promotes reproducible issues to the **Reporter**.
12. **Bug Hunters** and **LLM API** exchange reasoning (OpenAI-compatible, Anthropic, or Ollama).
13. **Reporter** sends draft findings back to the **Hunter** for review.
14. **Hunter** submits the finalized report to the **bug bounty platform** (HackerOne, Bugcrowd, etc.).

## Tech stack

| Layer | Technology |
|-------|------------|
| Runtime | Python 3.11+ |
| CLI | Typer, Rich |
| HTTP (guarded) | httpx |
| Models | Pydantic |
| MCP | Model Context Protocol Python SDK |
| LLM | OpenAI SDK, Anthropic SDK, Ollama HTTP API |
| Packaging | hatchling, Docker |
| CI | GitHub Actions + pytest |

Deeper design notes: [docs/TECHNICAL.md](docs/TECHNICAL.md)  
Recorded test output: [docs/RESULTS.md](docs/RESULTS.md)

## Setup

```bash
git clone https://github.com/your-org/bountyharness.git
cd bountyharness
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# edit .env with your LLM provider settings (optional for deterministic reports)
```

### Docker (optional)

```bash
docker build -t bountyharness:1.0 .
docker compose run --rm bountyharness version
# Local demo target (vulnerable app — local only):
docker compose --profile demo up demo-target
```

## Usage guide

### 1. Initialize a program workspace

```bash
bountyharness init my-program
# workspace: programs/my-program/
```

### 2. Import scope

From a file:

```bash
bountyharness import-scope programs/my-program --file ./scope.txt
```

Paste JSON or platform-style text:

```bash
bountyharness import-scope programs/my-program --text $'In scope\n*.example.com\n\nOut of scope\nstaging.example.com'
```

Show parsed scope:

```bash
bountyharness show-scope programs/my-program
```

### 3. Probe the scope guard

```bash
bountyharness probe programs/my-program https://api.example.com/
```

### 4. Run pipeline phases

Full run (with interactive approval for intrusive steps):

```bash
export BH_LLM_API_KEY=sk-...   # optional
bountyharness run programs/my-program
```

Selected phases, non-interactive, deterministic reports:

```bash
bountyharness run programs/my-program -p recon -p surface -p hunt -p verify -p report --yes --skip-llm
```

### 5. Review findings

```bash
bountyharness findings programs/my-program
bountyharness findings programs/my-program --verified
```

### 6. Export a report

```bash
bountyharness export-report programs/my-program <finding-uuid> -o report.md
```

### 7. Local bundled demo (scope block + verified finding + report)

```bash
bountyharness demo
```

### 8. MCP server

```bash
export BH_WORKSPACE=programs/my-program
python -m bountyharness.mcp.server
```

Expose tools such as `scope_http_get`, `scope_check_url`, `pipeline_run`, and `action_log_tail` to your MCP client.

### 9. Regenerate architecture diagram

```bash
pip install pillow
python scripts/generate_architecture_png.py
```

## Legal and ethics

**Only test systems you are authorized to test, within program scope and rules.**

- Respect platform policies (HackerOne, Bugcrowd, Intigriti, 0DIN, etc.) and program briefs.
- Do not use BountyHarness against third-party assets without written permission.
- Keep required researcher identification headers and rate limits configured in `scope.json` → `rules`.
- The bundled `demo/vulnerable_app` is for **local education and CI only** — do not deploy it publicly.

## License

MIT — see [LICENSE](LICENSE).