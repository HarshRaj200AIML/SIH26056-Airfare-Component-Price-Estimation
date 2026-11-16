# Stage 1 — Cloud Provider Evaluation

Prices were read from provider pricing pages on **2026-11-16**; they change, so re-check before
purchasing. Nothing here was purchased or provisioned.

## 1. What the workload actually needs

| Requirement | Value | Source |
|---|---|---|
| Backend | Python 3.12 + FastAPI + scikit-learn, **one process ≈ 352 MiB RSS** | Phase 6 load test |
| CPU | inference is CPU-bound: 50 concurrent users saturated **93 % of one core** at 72 req/s | Phase 6 |
| Disk for model | joblib artefacts + `src/` + `config/`: a few hundred MB; read-only at runtime | `backend/Dockerfile` |
| Database | PostgreSQL 16, one table, tiny row size, needs TLS + backups | `backend/alembic` |
| Frontend | static Vite bundle (1.3 MB) behind SPA fallback + same-origin `/api` proxy | `frontend/nginx.conf` |
| Deploy path | **GitHub Actions → SSH → `docker compose`** (existing workflows) | `.github/workflows/deploy-*.yml` |
| Public TLS | required on a real hostname | brief §10 |

The existing deploy workflows are SSH-based. A provider that requires replacing them with a new
platform adapter is more work and more risk than a plain Docker host.

## 2. Comparison

| Option | Docker | Managed PG | GitHub Actions fit | TLS | Cost/month (verified) | Main drawback |
|---|---|---|---|---|---|---|
| **VPS + Docker Compose + Caddy** (Hetzner / DigitalOcean / Linode) | Full | No (use Neon) | **Native** — existing SSH workflows work unchanged | Automatic (Caddy + Let's Encrypt) | VPS ≈ **$5–12**; Hetzner CX22-class list price not fetched this pass — confirm at hetzner.com/cloud | You own OS patching, backups, upgrades |
| **Render** | Yes (Dockerfile or image) | Yes | Needs a Render API key or dashboard, not SSH | Automatic on `*.onrender.com` | web **$7** (0.5 CPU/512 MB) + Postgres **$6** (256 MB) = **$13** | Only Singapore in Asia; free Postgres **expires after 30 days**; free web services spin down after 15 min |
| **Fly.io** | Yes (Machines) | Yes, **$38** Basic (HA) | `flyctl` + token | Automatic on `*.fly.dev` | Machine $3.69 (512 MB) / $6.70 (1 GB); Managed PG **$38** | Managed PG is the expensive part; volumes $0.15/GB |
| **Railway** | Yes | Yes (usage-billed) | Token/CLI | Automatic | Free $0 ($1/mo usage cap, 0.5 GB RAM) → Hobby **$5** min | Usage-based bill moves with traffic; 0.5 GB RAM free cap is below this app's footprint |
| **DigitalOcean App Platform** | Yes (image) | Yes | `digitalocean/app_action@v2` | Automatic | container **$5** (512 MiB) + dev DB **$7** | Fixed instance sizes; 512 MiB cannot hold two workers |
| **Cloudflare Workers / Freebuff Sites** | **No** (V8 isolates only) | D1 (SQLite), not PG | — | — | — | **Cannot run scikit-learn or PostgreSQL**; disqualified by the brief's "don't rebuild" constraint |

Free tiers were checked and rejected as unsuitable for *this* deployment: Render's free Postgres is
deleted after 30 days and its free web service cold-starts after 15 idle minutes, which would make a
demo's first prediction take ~1 minute. Railway Free caps a service at 0.5 GB RAM, below one worker's
352 MiB plus the OS. Fly has no free allowance for new organisations.

## 3. Recommended architecture

```
            ┌──────────────────────────────────────────────┐
 Internet ──▶ Caddy (443, automatic TLS, HSTS, CSP)        │  VPS, 2 vCPU / 4 GB, Ubuntu 24.04
            │   └─▶ nginx (SPA + /api proxy)  :80          │
            │        └─▶ uvicorn API (2 workers, non-root) │
            └───────────────┬──────────────────────────────┘
                            │ TLS (sslmode=require)
                    Managed PostgreSQL (Neon / provider)
```

Why this one:

- **Zero workflow rewrite.** `deploy-staging.yml` / `deploy-production.yml` already pull an image,
  run `alembic upgrade head`, restart, and smoke-test over SSH. A VPS is what they expect.
- **Cheapest honest option:** ≈ **$5–12/month** for the host, **$0** for a Neon free database
  (1 GB storage, 100 CU-hours/month, no card, permanent). Compare: Render $13, Fly $42+, DigitalOcean
  App Platform + managed DB ≈ $19.
- **TLS is not hand-managed:** Caddy obtains and renews certificates; HSTS/CSP are already declared in
  `deploy/Caddyfile`.
- **Region choice for India:** pick a Mumbai/Singapore/Frankfurt region; the app is latency-sensitive
  only on `/predict` (35 ms p50 domestically measured on a similar host).

### Cost table

| Item | Option | Monthly |
|---|---|---|
| App host | 2 vCPU / 4 GB VPS (Hetzner CX22-class or DO droplet) | $5–12 |
| Database (demo) | Neon Free (1 GB, 100 CU-h/month, scales to zero) | $0 |
| Database (production) | Neon Launch, pay-as-you-go ($0.106/CU-hour, $0.35/GB-month) | $0–15 |
| TLS | Caddy + Let's Encrypt | $0 |
| Domain | `.in` / `.com` | ~$10/year |
| **Staging total** | | **≈ $5–12** |
| **Production (same host, Neon Launch)** | | **≈ $10–25** |

A single 2 vCPU/4 GB host runs the API (2 × 352 MiB) plus Caddy and nginx comfortably; Phase 6 measured
93 % of one core at 50 concurrent users, so 2 vCPU covers ~2× that with headroom.

## 4. Required resources (when authorized)

1. 1 × VPS, Ubuntu 24.04, 2 vCPU / 4 GB / 40 GB SSD, SSH key auth, one regional choice.
2. 1 × managed PostgreSQL 16 database + a connection string with `sslmode=require`.
3. DNS: one A/AAAA record (`airfare.example.com`) → VPS IP.
4. GitHub: repository + `staging` / `production` environments.

## 5. Account setup instructions

**VPS (Hetzner example; DigitalOcean is identical in shape)**
1. Create the account, add a payment method (this is the step requiring your authorization).
2. Create a project → *Add server* → Ubuntu 24.04 → 2 vCPU/4 GB → region nearest your users →
   add your **public** SSH key (never a private key) → create.
3. Note the public IPv4. `ssh root@<ip>` once to confirm, then create a non-root deploy user.
4. Run `deploy/bootstrap-host.sh` on the host (installs Docker, enables ufw 22/80/443, caps logs).
5. Add the host's **public** key or a deploy key to GitHub Secrets as `STAGING_SSH_KEY`
   (a private key, pasted only into GitHub's secret store — never into a file in this repo).

**Neon**
1. Sign in, create a project in the closest region, PostgreSQL 16.
2. Copy the *pooled* connection string; append `?sslmode=require`.
3. Convert it to SQLAlchemy form: `postgresql+psycopg2://USER:PASSWORD@HOST/DBNAME?sslmode=require`.
4. Store it only in `/srv/sih26056/.env.production` (mode 600) and/or GitHub Secrets.

**DNS**
Create `A airfare.example.com → <ip>` (and `AAAA` only if the host has IPv6). Wait for propagation
before starting Caddy, otherwise certificate issuance fails.

## 6. Known limitations of this architecture

- **Single host:** no HA; a host failure is downtime until redeploy (RTO ≈ 15 min, see
  `backup_restore_report.md`).
- **Two uvicorn workers = two rate-limit buckets** (in-process limiter), so the effective limit doubles;
  documented, not fixed.
- **Model artefacts ship inside the image** (~350 MB memory per worker). Growing the number of workers
  grows RAM linearly — 4 GB supports two workers, not six.
- **Neon free tier scales to zero after 5 idle minutes**, so the first query after idling costs a
  cold start (~1 s); acceptable for a demo, disable scale-to-zero on a paid plan for production.
- **Provider snapshotting is not included** on a bare VPS: the cron + `pg_dump` plan in
  `backup_restore_report.md` must be installed, or use a managed DB for real backups.
