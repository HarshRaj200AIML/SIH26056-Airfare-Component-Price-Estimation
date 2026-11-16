# Stage 8 — Domain and HTTPS

**Result: BLOCKED / NOT APPLICABLE.** No domain is owned or delegated to this project, and this
environment has no DNS access, so no record was created and no certificate was issued. Nothing below
claims otherwise.

## 1. What can be verified today

| Item | State | Evidence |
|---|---|---|
| TLS on *some* origin serving this frontend | ✅ | the platform preview origin (`https://pv-….style.dev`) is HTTPS; Phase 7 recorded `location.protocol === 'https:'`, no mixed content |
| TLS on a project domain | ⛔ | no domain, no DNS zone |
| Redirect HTTP → HTTPS | ⛔ | requires a real hostname |
| HSTS | ⚠️ configured, not live | `deploy/Caddyfile` declares `Strict-Transport-Security "max-age=31536000; includeSubDomains"`; Caddy only serves the site once a certificate is issued, so HSTS can never reach a visitor over plain HTTP |
| CSP | ⚠️ configured, not live | same file; policy is `default-src 'self'` with `'unsafe-inline'` for styles only (Tailwind is compiled, Vite emits hashed scripts, the app makes no third-party requests) |
| Other headers | ⚠️ configured, not live | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `-Server` |
| Open ports | ✅ by design | `deploy/docker-compose.prod.yml` publishes only 80/443 (+443/udp); the API and nginx are `expose`d, not published; PostgreSQL is external and never exposed by this stack |
| Postgres exposed publicly | ✅ no | the production stack has no `db` service; the database is reached by DSN from the API only |

## 2. What is ready to make HTTPS work the moment a hostname exists

```
deploy/Caddyfile                  # automatic Let's Encrypt, HSTS, CSP, JSON access logs
deploy/docker-compose.prod.yml    # edge: caddy (80/443), web: nginx :80, api: uvicorn :8000
deploy/bootstrap-host.sh          # ufw default-deny, allows 22/80/443 only
```

Caddy obtains and renews the certificate automatically for `$APP_DOMAIN` once DNS resolves and ports
80/443 are reachable. If issuance fails the site does not come up, which is the safe failure mode.

## 3. Steps (requires the user's DNS access)

1. Decide the hostname, e.g. `airfare.<institute>.in` or a purchased `.in`/`.com`.
2. `A airfare.example.com → <vps-ip>`; add `AAAA` only if the host has IPv6. Wait for propagation.
3. `APP_DOMAIN=airfare.example.com` in `/srv/sih26056/.env.production`.
4. `docker compose -f deploy/docker-compose.prod.yml --env-file .env.production up -d edge`.
5. Verify (commands are the acceptance test, not decoration):

```bash
curl -sSI https://airfare.example.com/ | grep -i strict-transport-security
curl -sSI https://airfare.example.com/ | grep -i content-security-policy
curl -sS -o /dev/null -w '%{http_code} %{url_effective}\n' http://airfare.example.com/   # expect 308 → https
curl -sS https://airfare.example.com/ready                                              # expect {"status":"ready"}
openssl s_client -connect airfare.example.com:443 -servername airfare.example.com </dev/null 2>/dev/null | openssl x509 -noout -subject -issuer -dates
curl -sS https://airfare.example.com/ | grep -c 'http://'    # expect 0 absolute http URLs (no mixed content)
```

6. Only after step 5 passes should HSTS `preload` be considered; the current policy deliberately omits
   `preload` because it is hard to undo and requires submission.

## 4. CORS in the HTTPS deployment

Because the frontend and API share one origin through nginx (`/api` → `api:8000`), browsers make
same-origin requests and never trigger CORS. `CORS_ORIGINS` is therefore only needed for direct API
clients and must contain the **exact** public origin (never `localhost`, never `*`). The current
production template ships `CORS_ORIGINS=https://airfare.example.com` as a placeholder to be replaced.
