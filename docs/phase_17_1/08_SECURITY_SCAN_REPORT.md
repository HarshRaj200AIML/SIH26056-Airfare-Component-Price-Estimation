# 08 — Security Scan Report

## Scope

Available scanners and configuration-level security review of the backend, the dependency manifests
and the deployment configuration. No penetration testing and no live host.

## Baseline

Phase 17 closed with Bandit at 0 issues (after fixing B324 and B101), `pip-audit` clean against the
installed environment, `pip-audit -r requirements.txt` blocked by TLS interception, and `npm audit` at
0 vulnerabilities. Those findings were re-established rather than trusted.

## Work performed and exact results

### Bandit

Scanner: `bandit` from `artifacts/phase_17/venv_audit` (throwaway venv; the project venv stays on its
pinned ML stack).

```
artifacts/phase_17/venv_audit/Scripts/python.exe -m bandit -r backend/app -c pyproject.toml -f txt
```

Exit **0** — High 0, Medium 0, Low 0, Undefined 0, files skipped 0. The two Phase 17 fixes
(`hashlib.sha1(..., usedforsecurity=False)`, `assert` → `RuntimeError` guard) are still in place.

### pip-audit

```
artifacts/phase_17/venv_audit/Scripts/python.exe -m pip_audit --path .venv/Lib/site-packages
artifacts/phase_17/venv_audit/Scripts/python.exe -m pip_audit -r backend/requirements.txt
```

Both exit **0**: "No known vulnerabilities found".

**This resolves a Phase 17 limitation.** In Phase 17 the second command failed with
`SSLCertVerificationError: self-signed certificate in certificate chain` (corporate TLS interception).
In this session the same command reaches the index and resolves every requirement. It is recorded as
*verified in this session only*: the interception is environmental and can return.

### npm audit

```
cd frontend && npm audit --omit=dev
cd qa && npm audit
```

Both exit **1** with `npm error audit endpoint returned an error`. **Not obtained this session** —
this is a regression in *observability of* the dependency state, not evidence of a vulnerability.
Phase 17 measured 0 vulnerabilities for both trees; no dependency was added or changed in Phase 17.1,
so the manifests are unchanged since that result, but the claim cannot be re-verified now.

### Configuration and code review

| Area | Finding | Status |
|---|---|---|
| CORS | Explicit origin allow-list, no wildcard, `allow_credentials=False`, limited methods/headers | Verified (tests) |
| Debug mode | No `debug=True`; unhandled exceptions become a generic `500 INTERNAL_ERROR` with a request id, no traceback | Verified (`test_500_errors_do_not_leak_tracebacks`) |
| OpenAPI/Swagger | Hidden in production unless `EXPOSE_API_DOCS=true`; served in development. `nginx.conf` still forwards `/openapi.json`, which returns 404 when disabled (harmless proxy passthrough) | Verified (4 tests) |
| Authentication | Shared constant-time key on stored-data routes; production refuses to start without it | Verified (`07`) |
| Rate limiting | Per-IP sliding window; spoof-resistant client resolution added in this phase | Fixed / verified (`03`) |
| Body size | Declared `Content-Length` cap (32 KiB) → `413`; nginx caps at 64 KiB | Verified |
| Error responses | Uniform `{success:false,error:{code,message,details}}`; no secrets, no paths | Verified |
| SQL injection | All queries parameterised via SQLAlchemy; injection payload rejected by schema validation | Verified (existing test) |
| Unsafe deserialization | Only `joblib.load` of the trusted local model artefact; no pickle/YAML from request data | Verified by inspection |
| Path traversal | No user-controlled filesystem path: no uploads, no file-serving endpoints | Not applicable |
| File uploads | None implemented | Not applicable |
| Secret defaults | No credential defaults; `DATABASE_URL` default is a loopback placeholder, production requires `API_KEY`; env files are templates | Verified |
| Environment validation | `Settings` validates log level, API key in production, proxy trust; preflight validates 12+ names | Verified |
| Log safety | Access log: method, path, status, duration, resolved client. No headers, bodies, keys. Settings hide inputs in errors | Verified by inspection |
| Proxy trust | `TRUSTED_PROXY_IPS`, wildcard rejected, malformed chains rejected | Fixed (`03`) |
| TLS / HSTS / CSP | Caddy config sets HSTS, CSP, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy; **not executed** | Not tested |
| Container user | API image runs as uid 10001; frontend image has no `USER` directive (nginx:1.27-alpine) | Frontend item **deferred** (Phase 17 finding, unchanged) |

### Deployment configuration review

- Workflow service references are now statically validated (9 tests, `02`).
- The backup step no longer depends on a non-existent `db` service, and fails if the dump is empty.
- No credential is hardcoded anywhere in the repository; `.env.example` / `.env.production.example`
  contain placeholders only. `deploy/.env.production.example` was not read during this phase (values
  are operator-supplied); a new key was appended to it without reading.

## Files modified

Bandit-relevant code changes in this phase: `backend/app/core/client_ip.py` (new),
`config.py`, `middleware.py`, `main.py`, `Dockerfile`. None introduced a new scanner finding (Bandit
re-run after the edits: 0 issues).

## Evidence

- `artifacts/phase_17_1/logs/bandit_after.txt`
- `artifacts/phase_17_1/logs/pip_audit_after.txt`, `artifacts/phase_17_1/logs/pip_audit_requirements.txt`
- `artifacts/phase_17_1/logs/npm_audit_frontend.txt`, `artifacts/phase_17_1/logs/npm_audit_qa.txt`
- `artifacts/phase_17_1/logs/pytest_backend.txt`

## Limitations

- No dynamic scanner (ZAP, nuclei, nmap) was run: no deployed host, and running one against a local
  dev server is not evidence about production.
- `npm audit` unavailable this session; the last measured result is Phase 17's.
- TLS/CSP/HSTS headers were not executed or observed — configuration review only.
- Bandit's coverage of the frontend (TypeScript) is nil; ESLint is not configured in this project.
- This is not a penetration test and says nothing about the security of the host, Docker daemon or
  database.

## Remaining work

Re-run `npm audit` when the registry endpoint is reachable; add a `USER` directive (or a verified
unprivileged nginx base) to the frontend image; exercise the Caddy header set on a real host.
