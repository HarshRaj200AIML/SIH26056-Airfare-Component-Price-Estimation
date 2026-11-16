# Phase 7 — Domain and HTTPS

**Status: HTTPS verified on the platform preview origin · custom domain BLOCKED (no domain, no DNS
account, no hosting account).**

## 1. What was actually verified

| Check | Result | Evidence |
|---|---|---|
| The deployed build is served over TLS | ✅ `location.protocol === 'https:'` | Playwright smoke on `pv-48c703b46fb3-950e4d4c-d565-4de3-b361-b4c8f680e093.style.dev` |
| No mixed content | ✅ no `http://` asset or API request in the smoke run; console shows 0 errors | smoke run console log |
| API reachable from the page | ✅ same-origin `/api/v1/*` proxied over the same TLS origin | `/api/v1/model-info` 200 through the preview host |
| No secrets in the frontend bundle | ✅ no `127.0.0.1` host, no API key, no DB URL in `dist/assets/*.js`; the key is entered at runtime and stored client-side only | bundle grep |
| Insecure redirects | ✅ none introduced; no HTTP→HTTPS redirect rule exists to misconfigure because the app itself does not terminate TLS | config review |
| Certificate validity | Platform-managed wildcard certificate for `*.style.dev` (issued by the platform, not by this project) | HTTPS handshake succeeds |

That is **all** that can be verified without a domain.

## 2. What is not done, and why

| Item | Why blocked | Exact user action needed |
|---|---|---|
| Custom domain (`sih26056.example`) | No domain is owned/registered for this project, and inventing one would be dishonest | Register a domain (or use a provided institutional subdomain) and add the DNS records below |
| DNS records | Requires access to the registrar/DNS provider | Create `A`/`AAAA` (or `CNAME` for a PaaS target) for the frontend and `api.` for the API |
| TLS certificate for the custom domain | Requires DNS control (ACME HTTP-01/DNS-01) or platform domain binding | Add the domain in the hosting platform → certificate is issued automatically; or run Caddy/certbot on a VPS |
| HSTS | Must only be enabled after the domain serves HTTPS reliably | Add `Strict-Transport-Security: max-age=31536000; includeSubDomains` at the edge **after** the domain is live |
| Security headers (CSP, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`) | Edge configuration, no edge under project control in this environment | Add at proxy/CDN level; a CSP must allow the app's own bundle and fonts only |
| Cookie settings | Not applicable — no cookies are used (no session auth yet) | Revisit when user auth lands in Phase 8 |

## 3. Records to create once a domain exists

```
# frontend (static host or PaaS)
app.example.com      CNAME  <hosting-target>
# API (only if split-origin; otherwise /api stays behind the same host)
api.example.com      CNAME  <api-target>
# verification / TXT records as required by the platform
_acme-challenge…     TXT    <value from the ACME client>
```

Then:

1. Point the frontend build at the API (`VITE_API_BASE_URL=https://api.example.com` **or** keep
   same-origin and proxy `/api`).
2. Set `CORS_ORIGINS=https://app.example.com` on the API (comma-separated list supported — parsing bug
   fixed in Phase 7).
3. Verify with real requests:
   ```bash
   curl -sI https://app.example.com | grep -i strict-transport
   curl -s https://api.example.com/ready
   curl -s -X POST https://api.example.com/api/v1/predict -H 'Content-Type: application/json' -d '…'
   ```
4. Re-run the smoke checklist in `live_smoke_test_report.md` against the domain.

## 4. Current honest statement

The application is reachable over HTTPS only at a **platform preview URL**, which is not a production
domain, is not branded, and is not guaranteed to be stable. No custom domain, DNS record or
project-owned certificate exists. Claims of "domain configured" would be false.
