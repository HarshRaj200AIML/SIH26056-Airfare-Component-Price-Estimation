"""Liveness, health and readiness endpoints.

* ``/`` and ``/health`` describe the process and its dependencies and always answer 200, because a
  degraded service still needs to be observable.
* ``/ready`` is strict: 503 unless the model is loaded and (when persistence is enabled) the database
  answers a probe.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from backend.app.schemas.response import HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])
STARTED_AT = time.monotonic()

LANDING_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#101a2d">
  <meta name="description" content="A historical-model airfare component estimation API built for SIH 2026 problem statement SIH26056.">
  <title>Airfare Component Price Estimation | SIH26056</title>
  <style>
    :root {
      color-scheme: light;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: #17243b;
      background: #f4f7fb;
      font-synthesis: none;
      text-rendering: optimizeLegibility;
      -webkit-font-smoothing: antialiased;
      --muted: #64748b;
      --line: #e2e8f0;
      --navy: #101a2d;
      --blue: #2563eb;
    }
    * { box-sizing: border-box; }
    body { margin: 0; min-width: 320px; }
    a { color: inherit; }
    .shell { min-height: 100vh; overflow: hidden; }
    .topbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 20px;
      max-width: 1120px;
      margin: 0 auto;
      padding: 26px 28px;
    }
    .brand { display: flex; align-items: center; gap: 12px; font-size: 14px; font-weight: 750; letter-spacing: -.02em; }
    .brand-mark {
      display: grid;
      width: 38px;
      height: 38px;
      place-items: center;
      border-radius: 12px;
      color: white;
      background: linear-gradient(145deg, #3b82f6, #1d4ed8);
      box-shadow: 0 7px 18px #2563eb38;
    }
    .top-label { color: var(--muted); font-size: 13px; font-weight: 650; }
    main { max-width: 1120px; margin: 0 auto; padding: 38px 28px 76px; }
    .hero {
      position: relative;
      overflow: hidden;
      padding: clamp(32px, 6vw, 68px);
      border: 1px solid #ffffff24;
      border-radius: 28px;
      color: white;
      background:
        radial-gradient(ellipse at 86% 16%, #3979d84a, transparent 34%),
        radial-gradient(ellipse at 12% 100%, #1766bc38, transparent 42%),
        var(--navy);
      box-shadow: 0 24px 60px #1023441c;
    }
    .eyebrow {
      display: inline-flex;
      align-items: center;
      gap: 9px;
      padding: 8px 12px;
      border: 1px solid #ffffff26;
      border-radius: 999px;
      color: #d7e6ff;
      background: #ffffff0d;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: .07em;
      text-transform: uppercase;
    }
    .eyebrow span { width: 7px; height: 7px; border-radius: 50%; background: #53d49b; box-shadow: 0 0 0 4px #53d49b20; }
    h1 { max-width: 720px; margin: 26px 0 16px; font-size: clamp(36px, 6vw, 62px); line-height: 1.06; letter-spacing: -.055em; }
    .intro { max-width: 660px; margin: 0; color: #bdcbe0; font-size: clamp(16px, 2vw, 18px); line-height: 1.75; }
    .actions { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 30px; }
    .button {
      display: inline-flex;
      min-height: 46px;
      align-items: center;
      justify-content: center;
      gap: 9px;
      padding: 0 17px;
      border: 1px solid #ffffff35;
      border-radius: 11px;
      color: white;
      background: #ffffff0d;
      font-size: 14px;
      font-weight: 700;
      text-decoration: none;
      transition: transform .16s ease, background .16s ease;
    }
    .button:hover { transform: translateY(-2px); background: #ffffff19; }
    .button.primary { border-color: #3b82f6; background: #2563eb; box-shadow: 0 8px 18px #2563eb40; }
    .button.primary:hover { background: #1d4ed8; }
    .section-heading { display: flex; align-items: end; justify-content: space-between; gap: 20px; margin: 48px 0 18px; }
    .section-heading h2 { margin: 0; font-size: 21px; letter-spacing: -.035em; }
    .section-heading p { margin: 0; color: var(--muted); font-size: 13px; }
    .cards { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
    .card {
      min-height: 190px;
      padding: 22px;
      border: 1px solid var(--line);
      border-radius: 17px;
      background: #fff;
      box-shadow: 0 4px 16px #13294b08;
    }
    .card-icon {
      display: grid;
      width: 38px;
      height: 38px;
      place-items: center;
      border-radius: 11px;
      color: #2456b8;
      background: #edf4ff;
      font-size: 17px;
      font-weight: 800;
    }
    .card h3 { margin: 17px 0 7px; font-size: 16px; letter-spacing: -.02em; }
    .card p { margin: 0; color: var(--muted); font-size: 13px; line-height: 1.65; }
    .card-links { display: flex; flex-wrap: wrap; gap: 14px; margin-top: 15px; }
    .card-links a { color: var(--blue); font-size: 13px; font-weight: 700; text-decoration: none; }
    .card-links a:hover { text-decoration: underline; }
    .disclaimer {
      display: flex;
      gap: 13px;
      margin-top: 20px;
      padding: 18px 20px;
      border: 1px solid #f3dfae;
      border-radius: 14px;
      color: #694d16;
      background: #fff9e9;
      font-size: 13px;
      line-height: 1.65;
    }
    .disclaimer strong { display: block; margin-bottom: 2px; color: #523a0b; }
    footer { display: flex; justify-content: space-between; gap: 14px; margin-top: 34px; color: var(--muted); font-size: 12px; }
    footer a { color: #52647e; font-weight: 650; text-decoration: none; }
    footer a:hover { color: var(--blue); }
    @media (max-width: 760px) {
      .topbar { padding: 19px 20px; }
      main { padding: 22px 20px 50px; }
      .hero { border-radius: 22px; }
      .cards { grid-template-columns: 1fr; }
      .card { min-height: 0; }
      .section-heading { align-items: start; flex-direction: column; gap: 7px; margin-top: 36px; }
    }
    @media (max-width: 420px) {
      .top-label { max-width: 118px; text-align: right; line-height: 1.4; }
      .actions { align-items: stretch; flex-direction: column; }
      .button { width: 100%; }
      footer { flex-direction: column; }
    }
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after { scroll-behavior: auto !important; transition-duration: .01ms !important; }
    }
  </style>
</head>
<body>
  <div class="shell">
    <header class="topbar">
      <div class="brand"><span class="brand-mark" aria-hidden="true">₹</span><span>Airfare Component Estimation</span></div>
      <div class="top-label">SIH 2026 &nbsp;·&nbsp; SIH26056</div>
    </header>
    <main>
      <section class="hero" aria-labelledby="page-title">
        <div class="eyebrow"><span aria-hidden="true"></span> API service is online</div>
        <h1 id="page-title">Airfare Component<br>Price Estimation</h1>
        <p class="intro">Explore a machine-learning service that estimates domestic airfare from itinerary details. Built for Smart India Hackathon 2026 problem statement SIH26056, with a transparent API for predictions and supporting insights.</p>
        <div class="actions">
          <a class="button primary" href="https://sih26056-airfare-component-frontend.vercel.app/" target="_blank" rel="noopener noreferrer">Open Frontend <span aria-hidden="true">↗</span></a>
          <a class="button" href="/docs">Explore API <span aria-hidden="true">→</span></a>
        </div>
      </section>
      <div class="section-heading">
        <h2>Service resources</h2>
        <p>Documentation, API schema, and live service checks</p>
      </div>
      <section class="cards" aria-label="Service resources">
        <article class="card">
          <div class="card-icon" aria-hidden="true">API</div>
          <h3>Developer documentation</h3>
          <p>Browse interactive endpoint documentation or read the API reference.</p>
          <div class="card-links"><a href="/docs">Swagger UI →</a><a href="/redoc">ReDoc →</a><a href="/openapi.json">OpenAPI schema →</a></div>
        </article>
        <article class="card">
          <div class="card-icon" aria-hidden="true">✓</div>
          <h3>Service health</h3>
          <p>Check that the process is responding and whether it is ready to serve predictions.</p>
          <div class="card-links"><a href="/health">Health check →</a><a href="/ready">Readiness →</a></div>
        </article>
        <article class="card">
          <div class="card-icon" aria-hidden="true">₹</div>
          <h3>Try an estimate</h3>
          <p>Use the project frontend to submit itinerary details and view the model estimate.</p>
          <div class="card-links"><a href="https://sih26056-airfare-component-frontend.vercel.app/" target="_blank" rel="noopener noreferrer">Open frontend ↗</a></div>
        </article>
      </section>
      <aside class="disclaimer">
        <span aria-hidden="true">ⓘ</span>
        <div><strong>Historical model — not live pricing</strong>Estimates reflect patterns in historical training data. They are not live airline fares, ticket availability, or a guarantee of future prices.</div>
      </aside>
      <footer>
        <span>SIH 2026 &nbsp;·&nbsp; Problem statement SIH26056</span>
        <a href="/health">API service status</a>
      </footer>
    </main>
  </div>
</body>
</html>"""


def uptime_seconds() -> float:
    return round(time.monotonic() - STARTED_AT, 2)


def _database_status(request: Request) -> dict[str, Any]:
    settings = request.app.state.settings
    if not settings.persistence_enabled:
        return {"status": "disabled", "required": False}
    payload = request.app.state.database.check()
    payload["required"] = True
    return payload


@router.get(
    "/", summary="Project landing page", description="Project overview and API service links."
)
async def root() -> HTMLResponse:
    return HTMLResponse(content=LANDING_PAGE)


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Process health",
    description="Always 200 while the process is alive. Reports model and database status.",
)
async def health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    model_status = request.app.state.model_service.status_payload()
    database_status = _database_status(request)
    degraded = not model_status.get("loaded", False)
    if database_status.get("status") == "unavailable":
        degraded = True
    return HealthResponse(
        status="degraded" if degraded else "ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        uptime_seconds=uptime_seconds(),
        model=model_status,
        database=database_status,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Readiness",
    description="200 only when the model and required dependencies work.",
    responses={503: {"description": "A required dependency is unavailable."}},
)
async def ready(request: Request):
    model_status = request.app.state.model_service.status_payload()
    database_status = _database_status(request)

    checks = {"model": model_status, "database": database_status}
    model_ok = bool(model_status.get("loaded"))
    database_ok = database_status.get("status") in {"ok", "disabled"}
    is_ready = model_ok and database_ok

    if is_ready:
        message = "Service is ready to serve predictions."
    elif not model_ok:
        message = "Model is not loaded; predictions are unavailable."
    else:
        message = "Database is unreachable; prediction history is unavailable."

    payload = ReadinessResponse(ready=is_ready, checks=checks, message=message)
    return JSONResponse(status_code=200 if is_ready else 503, content=payload.model_dump())
