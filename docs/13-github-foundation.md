# 13 — GitHub Project Foundation (Task 12)

## 13.1 Repository name

`airfare-price-estimation-sih26056`
Alternatives: `sih26056-airfare-estimator`, `farecast-sih`. Prefer the problem-statement ID in the name:
it makes the submission traceable and unambiguous for evaluators.

Description: *"Regression-based airfare price estimation with booking-window features — SIH 2026,
problem statement SIH26056. FastAPI + scikit-learn/XGBoost + React."*

Topics: `sih`, `sih2026`, `machine-learning`, `regression`, `airfare`, `fastapi`, `react`,
`feature-importance`, `shap`, `tabular-data`.

## 13.2 Target folder structure (Phase 2+; only `docs/` exists now)

```
airfare-price-estimation-sih26056/
├── README.md
├── LICENSE                      # decide at Phase 2 (MIT for our code; data keeps its own licence)
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── docker-compose.yml
├── docs/                        # ← Phase 1 output (this repository state)
│   ├── 00-project-documentation.md
│   ├── 01-problem-analysis.md
│   ├── 02-market-research.md
│   ├── 03-functional-requirements.md
│   ├── 04-non-functional-requirements.md
│   ├── 05-dataset-feasibility.md
│   ├── 06-ml-strategy.md
│   ├── 07-architecture.md
│   ├── 08-database-design.md
│   ├── 09-api-specification.md
│   ├── 10-security-and-ethics.md
│   ├── 11-risk-assessment.md
│   ├── 12-roadmap.md
│   ├── 13-github-foundation.md
│   ├── 14-phase1-checklist.md
│   ├── SOURCES.md
│   ├── openapi.yaml             # generated snapshot (Phase 3)
│   └── model-card.md            # Phase 2
├── data/
│   ├── PROVENANCE.md            # URL, SHA-256, licence, retrieval date — mandatory
│   ├── raw/                     # git-ignored (or DVC), immutable
│   ├── interim/
│   └── processed/               # git-ignored; regenerable
├── notebooks/
│   ├── 01-eda.ipynb
│   ├── 02-feature-analysis.ipynb
│   └── 03-model-comparison.ipynb
├── ml/
│   ├── config/                  # yaml experiment configs (no secrets)
│   ├── data/                    # loaders, schema validation, dedup
│   ├── features/                # build_features.py — shared by train AND serve
│   ├── training/                # train.py, evaluate.py, tune.py, baselines.py
│   ├── explain/                 # shap + permutation importance
│   ├── registry/                # save/load/activate model versions
│   └── reports/                 # generated metrics + figures
├── models/                      # versioned artefacts (git-ignored except metrics.json/card)
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/                # config, security, errors, logging
│   │   ├── routers/             # searches, predictions, analytics, history, alerts, meta
│   │   ├── services/            # feature_builder (imports ml.features), inference, explain, analytics
│   │   ├── repositories/        # SQL
│   │   ├── schemas/             # Pydantic models
│   │   └── models/              # SQLAlchemy tables
│   ├── migrations/              # Alembic
│   └── tests/                   # unit + contract + auth matrix
├── frontend/
│   ├── src/{pages,components,features,lib,hooks}
│   └── ...
├── infra/
│   ├── Dockerfile.api
│   ├── Dockerfile.frontend
│   ├── nginx.conf
│   └── deploy/                  # compose.prod.yml, backup script
├── tests/                       # cross-cutting: e2e, schema/leakage assertions
└── .github/
    ├── workflows/{ci.yml,cd.yml,secret-scan.yml}
    ├── ISSUE_TEMPLATE/{bug.md,feature.md}
    └── pull_request_template.md
```

**One rule that matters more than the tree:** `ml/features/build_features.py` is imported by both the
training pipeline and the API. Two implementations of feature engineering is the most common way this
class of project silently fails.

## 13.3 README structure

1. Title + one-line description + SIH problem statement ID.
2. Badges: CI, licence, Python/Node versions (only if the badges actually resolve).
3. **What it does** — with a screenshot of the estimator (Phase 3).
4. **Honest status** — what is implemented, what is a target, what is a limitation.
5. Quickstart — `docker compose up`, or local backend/frontend steps.
6. Data — where it comes from, licence, period; link to `data/PROVENANCE.md`.
7. Model — algorithm, metrics table with n and split dates, link to model card.
8. API — link to `docs/openapi.yaml` and a 3-line curl example.
9. Repository map.
10. Roadmap + current phase.
11. Limitations and responsible-use statement.
12. Team + acknowledgements (data sources credited).
13. Licence.

## 13.4 Git branching strategy

Lightweight trunk-based with short-lived branches — appropriate for a small team and a 12-week project.

```
main        ──●──────────────●──────────────●──   (always deployable, protected, tagged releases)
               \            / \            /
develop     ────●──●──●──●─────●──●──●──●──       (integration branch; optional but used here)
                 \    /          \    /
feature/*         ●──●            ●──●             (≤ 3 days, squash-merged)
```

- `main`: protected; requires PR, green CI, one review; tagged `v1.0.0` per milestone.
- `develop`: integration; deployed to staging.
- `feature/<area>-<short-desc>` e.g. `feature/ml-chronological-split`.
- `fix/<issue>-<desc>`, `docs/<desc>`, `exp/<experiment-id>` for modelling spikes (never merged directly;
  findings go into a report PR).
- Commit convention: Conventional Commits (`feat:`, `fix:`, `docs:`, `exp:`, `refactor:`, `test:`,
  `chore:`). `exp:` is used for experiment commits so the modelling history is legible.
- PR template asks: which FR/NFR does this touch? Does it change the API contract? Does it touch
  features (leakage check)? Are docs updated?
- Never commit data files, `.env`, model binaries > 5 MB, or notebooks with outputs containing secrets.

## 13.5 Development milestones

See `12-roadmap.md` §Milestones. In GitHub: one milestone per phase gate, issues labelled
`area:data|ml|api|ui|infra|docs`, `priority:p0|p1|p2`, `type:feature|bug|experiment`.

## 13.6 Documentation folder strategy

- `docs/` holds **decisions and contracts** (this set), numbered in reading order, one topic per file.
- `docs/adr/` (Phase 2+) holds Architecture Decision Records: `0001-chronological-split.md`,
  `0002-target-encoding-strategy.md`, `0003-model-registry.md` — each with context, decision,
  consequences, alternatives rejected. This is how you answer "why did you do it that way?" in a
  viva without archaeology.
- `docs/model-card.md` is regenerated per model version and is the single source of truth for metrics.
- Generated artefacts (OpenAPI snapshot, metrics tables) are checked in **and** regenerated in CI, so
  drift shows up as a diff.
- Any external claim lives in `docs/SOURCES.md` with a URL; no unsourced statistics in the repo.

## 13.7 Environment configuration strategy

- **12-factor:** all configuration via environment variables; no config branching in code.
- **Files:** `.env.example` (committed, placeholders, documented), `.env` (git-ignored), `.env.test`
  (committed, non-secret test values). No `.dev.vars` duplicate.
- **Validation at startup:** `pydantic-settings` model with required fields; the process exits non-zero
  with a clear message listing missing keys. Fail fast beats a 500 at request time.
- **Precedence:** real environment > `.env` file > code defaults (defaults only for non-secrets).
- **Namespaces:** `APP_*` (env, log level, CORS origins), `DB_*`/`DATABASE_URL`, `AUTH_*`
  (issuer, audience, JWKS URL), `MODEL_*` (version, artefact dir), `FARE_API_*` (optional third-party
  keys, server-side only), `RATE_LIMIT_*`.
- **Frontend:** only `VITE_API_BASE_URL` and other public values baked at build time — **no secrets in
  the bundle, ever**.
- **Environments:** `local` (compose), `test` (CI, ephemeral containers), `staging`, `production`.
  Production secrets live only in the platform's secret store and are injected at runtime.
- **Rotation:** third-party keys rotate on a schedule and immediately if exposed; the app reads the
  current value from env, so rotation is a restart, not a code change.
