# Phase 17 — Final Handover

## State of the system right now

| Item | State |
|---|---|
| API | `http://127.0.0.1:8011` — hardened code, pid 1604, `/ready` 200 (model loaded, DB ok) |
| Frontend | `http://127.0.0.1:5175` — dev server, 200 |
| Database | SQLite `artifacts/dev_ui.db`, Alembic head `0003_phase12_16_integration` |
| Model | `phase3-v1.0.0`, SHA-256 `da384bc6…6f4` (**unchanged**) |
| Backend suite | 248 passed, 10 skipped, 1 accepted failure (exit 1) |
| Frontend | 64/64 unit, typecheck clean, build OK, 14/14 E2E |
| Deployed | **Nothing.** No public URL, no domain, no certificate, no container ran |

## What was changed (and how to undo it)

Four code/config edits and one new test file. Undo by restoring from
`artifacts/phase_17/backups/` (three files) or reverting the two additive template edits.

| Change | Revert |
|---|---|
| `config.py`: `expose_api_docs` + `docs_enabled` | restore `config.py.<stamp>.bak` |
| `main.py`: docs URLs gated | restore `main.py.<stamp>.bak` |
| `alert_service.py`: SHA-1 flag + assert guard | restore `alert_service.py.<stamp>.bak` |
| `backend/.env.example`, `deploy/.env.production.example`, `preflight_production_env.py` | remove the `EXPOSE_API_DOCS` lines |
| `backend/tests/test_phase17_hardening.py` | delete the file (4 tests) |

Reverting restores `/docs` in production and re-introduces the two Bandit findings. Nothing else changes.

## Exact next actions, in order

### 1. (Highest value, no infrastructure needed) Keep the local demo honest

```bash
# API (model load ~15 s; /ready only answers 200 after that)
export PYTHONPATH="." PYTHONIOENCODING=utf-8
./.venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8011

# Frontend
cd frontend && npm run dev -- --host 127.0.0.1 --port 5175
```

Demo checks: `/ready` 200, `/docs` 200, one prediction returns ₹6144.12 for
Delhi→Mumbai Economy, `days_left=15`. If the fare or interval differs, stop — the model or conformal
artifact was swapped.

### 2. Fix the two blocking deployment findings (still no deployment)

1. `deploy-production.yml` runs `docker compose exec db …`, but `deploy/docker-compose.prod.yml` defines no
   `db` service. Either add the service or replace the step with an explicit external-database migration.
2. Add `--proxy-headers --forwarded-allow-ips=<proxy subnet>` to the uvicorn command, otherwise every client
   shares one rate-limit bucket behind the proxy.

Then, for free: pin base images by digest and make `backend/Dockerfile` install the same dependency set the
tests ran against.

### 3. Run the PostgreSQL evidence that is missing

```bash
initdb -D /tmp/pg17 && pg_ctl -D /tmp/pg17 -o "-p 55432" start && createdb -p 55432 phase17_check
cd backend && DATABASE_URL="postgresql+psycopg2://$USER@localhost:55432/phase17_check" \
  ../.venv/Scripts/python.exe -m alembic upgrade head
cd .. && TEST_POSTGRES_URL="postgresql+psycopg2://$USER@localhost:55432/phase17_check" \
  PYTHONPATH=. ./.venv/Scripts/python.exe -m pytest backend/tests/test_postgres_integration.py backend/tests/test_phase9_schema.py -q -rs
```

Expect `10 passed` (today: 10 skipped). Then exercise `deploy/scripts/pg-backup.sh` and
`pg-restore.sh` against that same disposable cluster — they have never run.

### 4. Only then consider a deployment phase

Staging first, with PostgreSQL, Redis (if shared limits are wanted) and a domain; verify `/ready`, TLS,
security headers, two-client rate limits, and a restore drill before any production cut-over. Phase 17 does
not authorise this.

## Things that must never be assumed

1. **PostgreSQL is not verified.** Only the offline DDL is. Ten tests are skipped, `downgrade` never ran,
   the backup/restore scripts never executed.
2. **Redis is not implemented.** The limiter is per process; the effective limit is
   `workers × RATE_LIMIT_PER_MINUTE`.
3. **There is no authentication system.** One shared key; every key holder can read all prediction history.
   Alerts are scoped by a hash of that key, so rotating the key orphans them.
4. **Nothing is deployed.** No URL, no domain, no certificate, no image.
5. **The backend suite is not fully green.** One accepted failure and ten skips remain, on purpose.
6. **The model cannot be retrained here.** The Phase 3 CSVs are missing; treat
   `models/phase3/` as a precious binary.
7. **The route optimizer costs ~1.9 s per request** (54 estimates). Do not put it behind a tight timeout.
8. **Cold SHAP costs ~186 ms p50 / ~442 ms p95.** Only repeated identical inputs are fast (cache).

## Where to look for everything

| Question | Document |
|---|---|
| What is the architecture and what is wrong with it? | `ARCHITECTURE_AUDIT.md` |
| What exactly changed in the backend? | `BACKEND_ENGINEERING_REPORT.md` |
| Why is PostgreSQL "unverified"? | `DATABASE_ENGINEERING_REPORT.md` |
| How would Redis rate limiting work? | `RATE_LIMITING_ENGINEERING.md` |
| What are the auth limitations? | `AUTH_SECURITY_ENGINEERING.md` |
| Which security checks ran? | `SECURITY_HARDENING_REPORT.md` |
| How fast is the model? | `MODEL_SERVING_PERFORMANCE.md` |
| What was fixed/changed in the UI? | `FRONTEND_ENGINEERING_REPORT.md` |
| How do I know the service is healthy? | `OBSERVABILITY_RELIABILITY.md` |
| Which env var does what? | `ENVIRONMENT_CONFIGURATION_REPORT.md` |
| Are dependencies vulnerable? | `DEPENDENCY_AUDIT_REPORT.md` |
| How do I back up and restore? | `BACKUP_RECOVERY_GUIDE.md` |
| Exact test counts and exit codes | `PHASE_17_REGRESSION_REPORT.md` |
| What blocks a deployment? | `FUTURE_DEPLOYMENT_READINESS.md` |
| The 24-point summary | `PHASE_17_FINAL_REPORT.md` |

## Evidence hygiene

- Logs are under `artifacts/phase_17/logs/`; the throwaway scanner environment is
  `artifacts/phase_17/venv_audit/` (delete it freely — it is not used by the app).
- `artifacts/phase_17/venv_audit/` and `artifacts/phase_17/*.db` are disposable; the backups and the
  offline PostgreSQL DDL are not.
- No Git command was executed in Phase 17; nothing is committed.

Phase 17 ends here. Phase 18 was not started.
