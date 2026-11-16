# 07 — System Architecture (Task 7)

Design is production-oriented but resourced for a student deployment: one stateless API container, one
PostgreSQL container, one static frontend. Everything scales horizontally by adding replicas; nothing
depends on in-process state.

## 7.1 High-level architecture

```mermaid
flowchart TB
    subgraph Client["Client layer"]
        U["Passenger / Analyst<br/>(browser)"]
        UI["React SPA<br/>Vite + Tailwind + Recharts"]
    end

    subgraph Edge["Edge"]
        RP["Reverse proxy / TLS<br/>(Nginx or platform ingress)<br/>rate limit, gzip, static assets"]
    end

    subgraph API["Application layer (stateless)"]
        FA["FastAPI app<br/>routers: search · predict · analytics · history · alerts · meta"]
        VAL["Pydantic validation<br/>+ domain rules"]
        SVC["Service layer<br/>search · inference · analytics · history"]
        AUTH["Auth dependency<br/>JWT verify · optional anonymous"]
        REG["Model registry<br/>loads active artefact at startup"]
        EXPL["Explanation service<br/>SHAP / permutation"]
    end

    subgraph ML["ML artefacts (versioned, immutable)"]
        ART[("model_&lt;version&gt;.joblib<br/>encoders · feature list<br/>metrics.json · model card")]
    end

    subgraph Data["Data layer"]
        PG[("PostgreSQL 16<br/>users · airports · airlines · routes<br/>flight_searches · fare_predictions<br/>prediction_history · price_alerts")]
        OBS[("fare_observations<br/>historical corpus + self-collected snapshots")]
    end

    subgraph Offline["Offline / batch"]
        PIPE["Training pipeline<br/>ingest → validate → features → split → train → evaluate"]
        JOBS["Scheduled jobs<br/>observation polling (licensed APIs) · alert evaluation · feedback metrics"]
        OBJ[("Object storage<br/>raw data, Parquet, reports")]
    end

    U --> UI --> RP --> FA
    FA --> AUTH --> VAL --> SVC
    SVC --> REG --> ART
    SVC --> EXPL
    SVC --> PG
    PIPE --> OBS
    PIPE --> ART
    PIPE --> OBJ
    JOBS --> OBS
    JOBS --> PG
    OBS --> PIPE
```

**Reading the diagram.** The request path never trains. Training is offline and produces immutable
artefacts; the API only loads and applies them. That separation is what makes latency predictable,
rollbacks trivial, and evaluation reproducible.

## 7.2 Component-level architecture

```mermaid
flowchart LR
    subgraph FE["Frontend components"]
        F1["SearchForm<br/>origin · destination · date · cabin"]
        F2["PredictionCard<br/>fare · interval · confidence"]
        F3["AirlineComparisonTable"]
        F4["FareTrendChart<br/>(Recharts)"]
        F5["FeatureImportancePanel"]
        F6["HistoryList"]
        F7["AlertManager"]
        F8["ApiClient<br/>typed fetch · error mapping"]
        F9["State: server-state cache<br/>(TanStack Query)"]
    end

    subgraph BE["Backend modules"]
        B1["routers/searches.py"]
        B2["routers/predictions.py"]
        B3["routers/analytics.py"]
        B4["routers/history.py"]
        B5["routers/alerts.py"]
        B6["routers/meta.py (models, health)"]
        B7["services/feature_builder.py"]
        B8["services/inference.py"]
        B9["services/explain.py"]
        B10["services/analytics.py"]
        B11["repositories/*.py<br/>(SQL via SQLAlchemy Core)"]
        B12["core/config.py · security.py · errors.py · logging.py"]
    end

    F1 --> F8
    F8 --> B1
    F8 --> B2
    F8 --> B3
    F8 --> B4
    F8 --> B5
    F8 --> B6
    B2 --> B7 --> B8 --> B9
    B2 --> B11
    B10 --> B11
    B11 --> PG[("PostgreSQL")]
    B8 --> ART[("active model artefact")]
```

## 7.3 Data flow (prediction request, end to end)

```mermaid
sequenceDiagram
    autonumber
    participant UI as React SPA
    participant API as FastAPI
    participant V as Validator (Pydantic)
    participant S as SearchService
    participant FB as FeatureBuilder
    participant M as InferenceService
    participant X as ExplainService
    participant DB as PostgreSQL

    UI->>API: POST /api/v1/predictions {route, date, airline, cabin, duration?}
    API->>V: schema + domain validation
    V-->>API: 422 (code, field errors) on failure
    API->>S: persist search (validated, normalised)
    S->>DB: INSERT flight_searches RETURNING id
    DB-->>S: search_id
    S->>FB: build feature vector (days_left computed server-side)
    FB->>DB: lookup route, airline, reference data (cached)
    FB-->>M: feature row + extrapolation flags
    M->>M: encode → predict → interval
    M->>X: explain(feature row)
    X-->>M: top-k signed contributions
    M->>DB: INSERT fare_predictions (+ explanation JSONB, model_version)
    API-->>UI: 201 {predicted_fare, interval, confidence, top_features, model_version}
```

## 7.4 ML training pipeline

```mermaid
flowchart TD
    A["Raw corpus<br/>(Kaggle CSV/Parquet, self-collected snapshots)"] --> B["Ingest + hash<br/>record provenance, licence, retrieval date"]
    B --> C["Schema validation<br/>dtypes · ranges · enums · required columns"]
    C --> D["Cleaning<br/>duration parse · dedup · currency/tax basis check"]
    D --> E["Feature engineering<br/>route · distance · dow/month · holiday flags · days_left"]
    E --> F["Chronological split<br/>train 70 / val 15 / test 15 by departure_date<br/>+ group disjointness assert"]
    F --> G["Fold-safe preprocessing<br/>fit encoders/scalers on train folds only"]
    G --> H["Model training + time-series CV<br/>linear · ridge · lasso · RF · ET · HGB · XGB · CatBoost · LightGBM"]
    H --> I["Evaluation<br/>MAE · RMSE · R² · MAPE · MdAPE · p90 · interval coverage<br/>+ baselines (a)-(d)"]
    I --> J{"Beats baseline (d)<br/>by pre-registered margin?"}
    J -- no --> K["Document negative result;<br/>revisit features / scope"]
    J -- yes --> L["SHAP + permutation importance<br/>stability check across folds"]
    L --> M["Register immutable version<br/>model + encoders + feature list + metrics.json + model card"]
    M --> N["Publish report + update docs/ model card"]
    N --> O["Promote to serving (registry pointer)"]
```

## 7.5 ML inference pipeline

```mermaid
flowchart LR
    R["Validated request"] --> RV["Resolve entities<br/>route · airline · cabin · schedule"]
    RV --> DW["Compute days_left<br/>server-side only"]
    DW --> FV["Assemble feature row<br/>same order as training feature_list"]
    FV --> CK{"All features present &<br/>in training support?"}
    CK -- no --> LC["Fallback path<br/>route/hub prior · wider interval<br/>confidence=low · extrapolation_risk=true"]
    CK -- yes --> ENC["Apply persisted encoders/scalers"]
    ENC --> PR["model.predict"]
    LC --> PR
    PR --> INV["Inverse transform if log target"]
    INV --> IV["Interval from residual quantiles<br/>(or conformal calibration)"]
    IV --> EX["SHAP top-k contributions"]
    EX --> RS["Response + persist prediction row (model_version)"]
```

**Key property:** the feature builder is a single module used by *both* training and serving. A shared
code path is the practical defence against train/serve skew — the most common silent failure in ML
systems.

## 7.6 Backend architecture

- **Layering:** `routers` (HTTP, status codes) → `services` (business rules) → `repositories` (SQL) →
  `models` (DB) / `schemas` (API). Routers contain no SQL; repositories contain no business rules.
- **Configuration:** 12-factor env vars loaded and validated once at startup by
  `pydantic-settings`; the app refuses to start on missing/invalid config (fail fast, not fail later).
- **Errors:** one exception hierarchy mapped to the error envelope in `09-api-specification.md`;
  unhandled exceptions become `INTERNAL_ERROR` with a `request_id` and no stack trace.
- **Model lifecycle:** loaded at startup via the registry; `/readyz` returns 503 until loaded; hot
  reload by restart (deliberate simplicity — no dynamic code loading from the DB).
- **DB access:** SQLAlchemy Core/2.0 with bound parameters only; Alembic migrations; connection pool
  sized for the container.
- **Caching:** in-process LRU for reference data (airports/airlines/routes) with a TTL; analytics
  responses cached briefly (60 s) with an ETag.
- **Observability:** structured JSON logs (`request_id`, `route`, `status`, `latency_ms`,
  `model_version`), `/healthz`, `/readyz`, `/metrics` (Prometheus format).

## 7.7 Frontend architecture

- **Stack:** React + Vite, TypeScript, Tailwind CSS, Recharts (chosen over Plotly for bundle size and
  React-native composition; Plotly only if 3-D/interactive statistical charts become necessary).
- **Data layer:** TanStack Query for server state (caching, retries, request deduplication); no global
  store for server data; local component state for form inputs.
- **Structure:** `pages/` (Estimator, Compare, Trends, History, Alerts) → `components/` (dumb,
  presentational) → `features/<domain>/` (hooks + API calls) → `lib/apiClient.ts` (typed, maps error
  codes to user-facing messages).
- **Honesty in UI:** every estimate displays its interval, confidence badge, model version and a
  one-line disclaimer ("estimate based on historical data from <period>; not a booking quote").
- **Accessibility:** labelled inputs, visible focus, keyboard-operable date pickers, charts paired with
  data tables (NFR-022).

## 7.8 Deployment architecture

```mermaid
flowchart TB
    subgraph GH["GitHub"]
        REPO["Repository<br/>main ← develop ← feature/*"]
        CI["CI: lint · typecheck · tests · build · secret scan · docker build"]
        REL["Tagged release<br/>CHANGELOG + model version"]
    end

    subgraph Host["Cloud host (single VM / managed container platform)"]
        direction TB
        EDGE["Ingress + TLS<br/>rate limiting"]
        subgraph DC["Docker Compose project"]
            FE["frontend container<br/>nginx serving built SPA"]
            API1["api container (replica 1)<br/>uvicorn · 2 workers"]
            API2["api container (replica 2, optional)"]
            DB[("postgres container<br/>volume-backed")]
        end
        VOL[("Persistent volume<br/>PG data · model artefacts")]
    end

    subgraph Ext["External (optional, licensed)"]
        AMA["Amadeus / Travelpayouts<br/>fare polling (within ToS)"]
    end

    REPO --> CI --> REL --> Host
    EDGE --> FE
    EDGE --> API1
    EDGE --> API2
    API1 --> DB
    API2 --> DB
    DB --> VOL
    VOL --> API1
    API1 -.->|scheduled job| AMA
```

- **CI/CD:** on PR → lint, typecheck, tests, build; on `main` → build images, tag, deploy by pulling
  the tagged image. Migrations run as an explicit release step (not at app boot in production).
- **Secrets:** injected as environment variables from the platform's secret store; never baked into
  images; `.env` is git-ignored and `.env.example` documents the contract.
- **Model deployment:** artefacts are copied into a versioned path in the image or a mounted volume;
  promotion = changing `MODEL_VERSION`. Rollback = pointing back at the previous version.
- **Backups:** nightly `pg_dump` to object storage; restore procedure documented and tested once.

## 7.9 Why these choices

| Decision | Reason | Rejected alternative |
|---|---|---|
| FastAPI | Async I/O, native Pydantic validation, auto OpenAPI docs (needed for the API contract deliverable), minimal boilerplate | Django REST (heavier, ORM-centric), Flask (manual validation) |
| Pydantic v2 | Validation is a first-class deliverable (FR-012); generates the OpenAPI spec from code so docs cannot drift | Hand-written validators |
| PostgreSQL | Relational integrity for users→searches→predictions; JSONB for explanation payloads; strong indexing; free | MongoDB (no FK integrity for history/alerts), SQLite (weak concurrency) |
| Joblib artefacts + registry | Simple, reproducible, no server dependency | MLflow server (operationally heavy for this scope; can be adopted later) |
| SHAP + permutation importance | Model-agnostic explanation satisfies FR-011 for any winning model | Coefficients only (linear-only), LIME (less stable) |
| Recharts | Small, declarative, React-native | Plotly (larger bundle) |
| Docker Compose | One-command reproducible stack for judges (NFR-026) | Kubernetes (over-engineering for this scale) |

## 7.10 Component responsibilities summary

| Component | Responsibility | Explicitly not responsible for |
|---|---|---|
| React SPA | Input capture, presentation, client-side validation hints | Any fare computation or business rule |
| FastAPI routers | HTTP semantics, auth, status codes | Feature engineering, SQL |
| Service layer | Domain rules (booking window, eligibility, cold-start flags) | HTTP details |
| Feature builder | Single source of truth for features (train == serve) | Model choice |
| Inference service | Load artefact, predict, invert transform, interval | Data validation |
| Explain service | Top-k attributions | Global training |
| Repositories | Parameterised SQL, transactions | Business rules |
| Training pipeline | Ingest→evaluate→register | Serving |
| Scheduler | Poll licensed APIs, evaluate alerts, compute feedback metrics | User-facing latency path |
