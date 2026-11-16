# Stage 12 — Public Smoke Testing

**Result: NOT RUN. There is no public URL to test.** The 16 checks below are the acceptance suite; the
equivalent checks that *can* run here are recorded with their real results so the delta is explicit.

## 1. Why this is not a public test

| Requirement for a public smoke test | State |
|---|---|
| Publicly resolvable hostname | ⛔ none |
| Public HTTPS endpoint | ⛔ none |
| Hosted database | ⛔ none |
| Deployed build | ⛔ none |

The local production-mode runtime (`qa/start_staging.sh`) is **not** a deployment: it listens on
`127.0.0.1`, has no DNS, and its TLS is only the platform preview origin for the frontend. Reporting it
as a public deployment would be false.

## 2. Acceptance suite and current state

| # | Check | Public result | Local-equivalent result (2026-11-16) |
|---|---|---|---|
| 1 | Frontend loads over HTTPS | ⛔ NOT RUN | ✅ 200 on the production build; `location.protocol === 'https:'` on the preview origin |
| 2 | Dashboard renders | ⛔ NOT RUN | ✅ screenshot `smoke-01-dashboard.png` |
| 3 | Model information loads | ⛔ NOT RUN | ✅ `phase3-v1.0.0`, 300,153 rows, 6 airlines, 30 routes |
| 4 | Prediction succeeds | ⛔ NOT RUN | ✅ ₹3,390.58 |
| 5 | Prediction interval renders | ⛔ NOT RUN | ✅ ₹1,519.43 – ₹5,261.73 (80 % nominal, 81.92 % empirical) |
| 6 | Explanation loads | ⛔ NOT RUN | ✅ 8 shown + 12 omitted, SHAP TreeExplainer |
| 7 | Contributions reconstruct the estimate | ⛔ NOT RUN | ✅ 21,047.50 + 12,074.51 − 978.56 = 32,143.45 (exact) |
| 8 | Prediction persists | ⛔ NOT RUN | ✅ `persisted: true`, row visible in PostgreSQL |
| 9 | History retrieves it | ⛔ NOT RUN | ✅ 200 with key, 2 rows listed |
| 10 | API-key authorization works | ⛔ NOT RUN | ✅ 401 without key, 200 with |
| 11 | Invalid requests rejected | ⛔ NOT RUN | ✅ 422 (`days_left: 0`), 404 (unknown route), 413 (>32 KiB), 429 (rate limit) |
| 12 | Mobile layout | ⛔ NOT RUN | ✅ 390×844, 0 px horizontal overflow, drawer usable |
| 13 | No console errors | ⛔ NOT RUN | ✅ 0 errors across the full flow |
| 14 | HTTPS valid | ⛔ NOT RUN | ⚠️ platform certificate only; no project certificate |
| 15 | Backend readiness | ⛔ NOT RUN | ✅ `/ready` 200 (4.8 ms warm, 69 ms on first hit) |
| 16 | DB survives backend restart | ⛔ NOT RUN | ⚠️ **not tested** — no container runtime to restart |

Recorded artefacts: screenshots `smoke-01…09` in `docs/phase_7/screenshots/`; browser Chromium (Cloud
panel); timestamps 2026-11-16.

## 3. The exact test to run after deployment

```bash
BASE=https://<deployed-host>
curl -sS -o /dev/null -w 'ready %{http_code} %{time_total}s\n' $BASE/ready
curl -sS $BASE/api/v1/model-info | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d["version"], d["dataset"]["rows"])'
BODY='{"airline":"IndiGo","source_city":"Delhi","destination_city":"Mumbai","duration":2.17,"stops":"zero","days_left":15,"cabin":"Economy"}'
curl -sS -X POST $BASE/api/v1/predict -H 'Content-Type: application/json' -d "$BODY" | python3 -m json.tool
curl -sS -X POST $BASE/api/v1/predict/explain -H 'Content-Type: application/json' -d "$BODY" | python3 -c 'import sys,json;d=json.load(sys.stdin);c=d["contributions"];print(len(c), d["baseline_fare"]+sum(x["contribution_inr"] for x in c), d["prediction"]["estimated_fare"])'
curl -sS -o /dev/null -w 'history-no-key %{http_code}\n' $BASE/api/v1/predictions      # expect 401
curl -sS -H "X-API-Key: $KEY" $BASE/api/v1/predictions | head -c 200                  # expect 200 + rows
```
Expected: readiness 200; the two reconstruction numbers within ₹0.05; 401 then 200. Then take the nine
screenshots again from the public origin — the ones in this repository are from the local runtime and
must not be presented as hosted evidence.
