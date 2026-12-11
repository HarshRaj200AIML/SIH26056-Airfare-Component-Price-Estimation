# Phase 19 — Security and Privacy

## Data handling

- All computation happens locally on this computer. There is no external AI/LLM call, no telemetry
  and no third-party network request in the explanation path.
- The assistant receives only the itinerary and the question; the explanation is recomputed on the
  server. Client-supplied contributions, baselines or facts are impossible (`extra="forbid"`).
- The frontend displays API values; it does not persist explanation payloads beyond the existing
  session-storage prediction used by the app.
- No API key, secret or environment value is returned by any Phase 19 endpoint.

## Error sanitization

A model/explainer failure returns a 503 with a public error code and a message that contains only
the exception type. The full message remains in server logs and in an internal `error_detail` field
used for diagnosis. Live scans of explanation responses found none of `C:\\`, `.joblib`, `Traceback`,
`best_model` or `SHAP_PATH`.

## Access control

- Every POST path is covered by the existing per-IP rate limiter.
- `POST /explanations/batch` additionally uses `require_api_key`; it is a no-op when no key is
  configured and enforced when one is.
- Phase 18 row explanations require a valid job id and only read already-predicted rows.
- No new authentication bypass, permissive CORS change or debug endpoint was added.

## Input limits

| Limit | Value |
|---|---|
| `top_k` | 1–20 |
| Question length | 2–400 characters |
| Batch rows | 10 (`EXPLANATION_MAX_BATCH_ROWS`) |
| Batch duration | 30 s (`EXPLANATION_MAX_BATCH_SECONDS`) |
| Unknown request fields | rejected |

## Dependency audit (2026-11-28)

| Tool | Result |
|---|---|
| Bandit (`backend/app`) | **0 findings** (`evidence/bandit.txt`, exit 0) |
| npm audit (production, frontend) | **0 vulnerabilities** across 291 dependencies (`evidence/npm-audit-prod.json`) |
| pip-audit (`requirements.txt`) | **8 advisory entries in 3 packages** — pyarrow 21.0.0 (PYSEC-2026-113, alias duplicated), pytest 8.4.2 (PYSEC-2026-1845, duplicated), black 25.12.0 (PYSEC-2026-2120/2121/CVE-2026-114134) |

The pip-audit findings are **pre-existing upstream advisories published after the Phase 18 audit**
(Phase 18 recorded “No known vulnerabilities found”). They are not introduced by Phase 19:

- pyarrow is a data dependency; the advisory concerns an Apache Arrow C++ IPC-file path not exposed
  through the Python bindings in this project's usage, and Phase 19 does not read Arrow IPC files.
- pytest and black are development tools, not runtime dependencies of the API.

No dependency was upgraded in this phase, because that would change the locked inference environment
outside the Phase 19 scope and could alter the verified model environment. The findings are recorded
for the next dependency-maintenance phase.

## Non-claims

The API does not provide authentication for the single-explanation endpoint beyond the project's
existing model, and the explanation is not a security control. It is an interpretability surface.
