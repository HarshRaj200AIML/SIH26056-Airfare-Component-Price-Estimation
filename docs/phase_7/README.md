# Phase 7 — Production Deployment, CI/CD, Monitoring & SIH Submission

Executed 2026-11-16 against the Phase 1–6 tree. **Final decision: DEPLOYMENT BLOCKED** (see
`phase_7_final_report.md`) — the application was verified in a production-mode runtime on this host, but
no public staging deployment exists because the environment has neither a Docker daemon nor cloud
credentials.

## Reports

| File | Content |
|---|---|
| [`git_release_checkpoint.md`](git_release_checkpoint.md) | Repo audit, ignore rules, commit `b97972c`, tag `phase-6-qa-complete` |
| [`docker_runtime_report.md`](docker_runtime_report.md) | BLOCKED (socket permissions) + the CORS crash it would have caused, found and fixed |
| [`deployment_architecture.md`](deployment_architecture.md) | Mermaid architecture, boundaries, provider trade-offs, env matrix |
| [`backend_deployment.md`](backend_deployment.md) | Production settings, 2-worker run, endpoint results, defects |
| [`frontend_deployment.md`](frontend_deployment.md) | Build, SPA fallback, env handling, live route checks |
| [`domain_https_report.md`](domain_https_report.md) | TLS verified on the preview origin; custom domain BLOCKED with exact user actions |
| [`ci_cd_report.md`](ci_cd_report.md) | CI + staging/production delivery workflows, guards, rollback, limits |
| [`environment_configuration.md`](environment_configuration.md) | Real variable names, checklists, rotation, exposure procedure |
| [`monitoring_report.md`](monitoring_report.md) | JSON logs, probes, measured thresholds, incident runbook |
| [`backup_recovery_plan.md`](backup_recovery_plan.md) | **Restore tested** (5 rows → 5 rows), RPO/RTO, encryption, drill |
| [`live_smoke_test_report.md`](live_smoke_test_report.md) | 18 live checks, timings, failed-request log, blockers |
| [`final_technical_documentation.md`](final_technical_documentation.md) | 16-section technical submission for judges |
| [`sih_presentation_outline.md`](sih_presentation_outline.md) | 13 slides with timing |
| [`sih_speaker_notes.md`](sih_speaker_notes.md) | Slide-by-slide script + quick answers |
| [`sih_demo_script.md`](sih_demo_script.md) | 4-minute demo, expected outputs, fallbacks |
| [`sih_viva_questions.md`](sih_viva_questions.md) | 34 Q&A + difficult follow-ups |
| [`deployment_checklist.md`](deployment_checklist.md) | Every gate with evidence or blocker |
| [`phase_7_final_report.md`](phase_7_final_report.md) | Final report and release decision |

Evidence: `screenshots/` (9 live-build captures), `evidence/` (docker probe output, deployment logs).

## What changed in the codebase in Phase 7

| File | Change | Why |
|---|---|---|
| `backend/app/core/config.py` | `CORS_ORIGINS` parses comma-separated **and** JSON; `NoDecode` | the compose file's value crashed the app at import (would have crash-looped the container) |
| `backend/tests/test_config_env.py` | 4 new tests | regression coverage for deployment env parsing |
| `frontend/vite.config.ts` | shared proxy for `preview`; `allowedHosts` from env | exercise the production build behind a proxy locally |
| `qa/start_staging.sh` | reproducible staging runtime (build + 2 workers + preview, start/stop/status) | makes the verified deployment repeatable |
| `.github/workflows/deploy-{staging,production}.yml` | gated delivery workflows with model-artefact guard, approvals and rollback | CD structure for the chosen host (unexecuted here) |
| `docs/phase_7/*` | this documentation set | SIH submission + release evidence |

## Reproduce the verified runtime

```bash
PGBIN=./.venv/lib/python3.12/site-packages/pgserver/pginstall/bin
$PGBIN/pg_ctl -D /tmp/pgdata_phase6 -o "-h 127.0.0.1 -p 5433 -k /tmp/pgdata_phase6" -l /tmp/pg_phase6.log start
bash qa/start_staging.sh start          # builds frontend, starts API :8100 (2 workers) + preview :3000
bash qa/start_staging.sh status
```

## Honest status summary

| Area | State |
|---|---|
| Repository & release tag | ✅ done (`phase-6-qa-complete`) |
| Docker build/run | ❌ BLOCKED — `permission denied` on the daemon socket, `NoNewPrivs: 1` |
| Production-mode application runtime | ✅ verified on this host (2 workers, PG 16.2, JSON logs, key auth) |
| Public staging deployment | ❌ BLOCKED — no provider account/credentials |
| Custom domain + TLS for a domain | ❌ BLOCKED — no domain, no DNS access (platform TLS verified) |
| CI | ✅ workflow present and locally reproduced; not run on GitHub |
| CD workflows | ⚠️ written with fail-fast guards; never executed |
| Monitoring | ✅ logs/probes/thresholds; ❌ no hosted alerts |
| Backups | ✅ tested restore; ❌ no provider snapshots configured |
| Live smoke test | ✅ 18/18 on the verified runtime |
| SIH documentation / presentation / viva | ✅ complete |
