# Test and validation results

Captured on the v1 implementation branch in the Cloud Agent environment (UTC).

## Unit & integration tests

```
pytest -q
..............                                                           [100%]
14 passed in 2.24s
```

### Coverage highlights

| Area | Tests |
|------|-------|
| Scope guard | Wildcards, CIDR, default-deny, schemes/ports, rate limits, IDN, redirect re-check, DNS/OOS IP, HackerOne-style parsing |
| HTTP client | Blocked URL logging, redirect to out-of-scope host blocked |
| Action log | Append-only JSONL |
| Demo integration | Local vulnerable app: scope block + verified finding + report file |

## End-to-end CLI demo

```
bountyharness demo --workspace /tmp/bh-demo-ws
Scope blocked out-of-scope host
Verified finding: Reflected input in response (XSS candidate)
Report drafted: /tmp/bh-demo-ws/reports/<finding-id>.md
```

## Docker

`docker build -t bountyharness:1.0 .` is exercised in GitHub Actions CI. The Cloud Agent VM used for development did not have the Docker daemon installed; rely on CI for image build verification.

## Regenerating architecture diagram

```
# Requires Graphviz (`apt install graphviz` or `brew install graphviz`) and Pillow.
pip install pillow
python scripts/generate_architecture_png.py
```

Output: `docs/architecture.png` (Graphviz `dot`, rankdir=TB, about 3000×2080 so it stays legible at the README's 1200px width, embedded icons). The generator checks that labels do not cover nodes and that the PNG is at least 2400px wide.