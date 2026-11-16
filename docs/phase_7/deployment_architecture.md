# Phase 7 — Deployment Architecture

## 1. Logical architecture (target)

```mermaid
flowchart TB
    subgraph Internet
        U[User browser<br/>desktop · mobile]
    end

    subgraph Edge["Edge / TLS"]
        RP[Reverse proxy or platform edge<br/>HTTPS · HSTS · security headers<br/>SPA fallback · gzip/brotli]
    end

    subgraph App["Application tier"]
        FE[React 19 static build<br/>dist/ · immutable assets<br/>no secrets in bundle]
        API1[FastAPI · uvicorn worker 1<br/>model in memory]
        API2[FastAPI · uvicorn worker 2<br/>model in memory]
    end

    subgraph Data["Data tier"]
        PG[(PostgreSQL 16<br/>prediction_history<br/>daily backups, PITR where available)]
    end

    subgraph Artefacts["Model artefacts"]
        M[best_model.joblib · feature_schema.json<br/>conformal.json · model_metadata.json<br/>version-pinned phase3-v1.0.0]
    end

    U -->|HTTPS 443| RP
    RP -->|static files| FE
    FE -->|same-origin /api/v1/*| RP
    RP -->|proxy| API1
    RP -->|proxy| API2
    API1 --> PG
    API2 --> PG
    API1 -.->|load at boot, read-only| M
    API2 -.->|load at boot, read-only| M
```

Trust boundaries:

- **Browser → edge**: untrusted input; TLS terminates here; the SPA never receives a database
  credential or the model artefact.
- **Edge → API**: same-origin proxy, so the browser needs no CORS exception in production and the API
  can stay on a private network.
- **API → PostgreSQL**: private network only; the database port is never published publicly.
- **API → artefacts**: read-only mount; version checked against `EXPECTED_MODEL_VERSION` at startup.

## 2. Environments

| Environment | Frontend | Backend | Database | Purpose |
|---|---|---|---|---|
| **Local dev** | Vite dev server `:3000` (HMR, `/api` proxy) | uvicorn `--reload :8000` | PostgreSQL `:5433` (bundled binaries) or SQLite | day-to-day work |
| **Staging (verified here)** | production build served by `vite preview :3000` with the same proxy | uvicorn `--workers 2 :8100`, `ENVIRONMENT=production`, JSON logs, API key on | PostgreSQL 16.2 `:5433`, real migrations | smoke tests, QA evidence |
| **Production (target)** | static build on CDN/edge | 2+ workers behind the platform proxy, autoscaled | managed PostgreSQL with backups | end users |

## 3. Data flow (prediction)

1. Browser posts the 7 model inputs to `/api/v1/predict` (same origin).
2. Edge forwards to a FastAPI worker; middleware assigns `X-Request-ID`, enforces size limit, rate
   limit, CORS and (for history) the shared API key.
3. Pydantic validates, the service checks the value against the model's own allowlists, sklearn
   pipeline predicts, the conformal calibrator widens the interval by cabin.
4. The row is written to `prediction_history` (fails soft: `persisted:false` + warning).
5. JSON envelope returns with `request_id`, `prediction`, interval, `model`, `warnings`.

## 4. Provider evaluation (no provider was provisioned)

The deployment target is not selected by this phase because no cloud account or credentials were
available. The table records the trade-offs that decide it — it is a decision aid, not a claim that any
of these was tested.

| Option | Fit for this app | Cost reality | Key risk |
|---|---|---|---|
| **Managed PaaS (e.g. Render / Railway)**: Docker web service + managed Postgres | Strong: Dockerfile exists, env vars, health checks, releases + rollback | Free tiers sleep/spin down and give small DBs with limited backup retention; real use is ~$7–25/mo | Free tier is not production-grade; cold starts distort latency evidence |
| **Fly.io / small VM + `docker compose`** | Strong: full control, persistent volumes, regions close to users | Pay-as-you-go; a 1 vCPU/1 GB VM sustains this API (measured: 93 % of one core at 50 users) | You own patching, backups, TLS renewal unless using the platform edge |
| **AWS ECS/Fargate + RDS** | Scales cleanly, IAM, automated RDS backups/PITR | Highest operational and cost floor for a prototype | Complexity for a 6-person team; RDS minimum instance cost |
| **Static host (Cloudflare Pages/Netlify) + external managed Postgres + small API host** | Excellent frontend performance and free TLS | Frontend free; API+DB still need a host | Two origins → CORS becomes a real configuration surface |
| **Serverless/Workers-only** | **Not viable**: the API is Python + sklearn/scipy + joblib | — | Workers cannot run this model stack without a rewrite |

A managed relational database with automated backups is required for production; an ephemeral free
tier is acceptable **only** for staging, and the backup plan below says so explicitly.

## 5. Deployment dependencies

1. Model artefact available to the image/process (`models/phase3/best_model.joblib`, 8.3 MB, plus JSON
   metadata). Not in git by design.
2. PostgreSQL reachable from the API with a least-privilege role.
3. Migration applied **before** traffic (`alembic upgrade head`, then assert the table exists — the
   Phase 6 bug class).
4. `CORS_ORIGINS` matching the real frontend origin(s) (comma-separated; parsing fixed in Phase 7).
5. `API_KEY` provisioned from the platform secret store if history is enabled.
6. Frontend built with `VITE_API_BASE_URL` empty (same-origin) or set to the API origin.

## 6. Scaling notes (from measured data)

- CPU-bound inference: 50 concurrent users saturated **one** core (93 %) at 72 req/s; 7 of 8 cores idle.
  Scale with workers/processes first (`--workers N`, each loads its own ~350 MiB model copy), then replicas.
- In-process rate limiting multiplies with workers — move to Redis or the edge before scaling out.
- Database is not the bottleneck at these volumes (2,099 writes in 30 s with 0 errors).
