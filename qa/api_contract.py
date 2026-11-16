"""Phase 6 — API contract verification against real running instances.

Runs ~50 checks against five separately configured uvicorn instances so that failure modes are
exercised for real instead of being simulated:

    8010  PostgreSQL-backed, persistence on, rate limit off, no API key   (happy path)
    8011  SQLite, rate limit 3/min                                        (429 behaviour)
    8012  SQLite, API_KEY set                                             (401 behaviour)
    8013  DATABASE_URL pointing at a closed port                          (database down)
    8014  MODEL_DIR pointing at a missing directory                       (model down)

Usage:
    ./.venv/bin/python qa/api_contract.py

Writes docs/phase_6/evidence/api_contract_results.json and api_contract_results.xml (JUnit).
Exit code is non-zero when any check fails.
"""

from __future__ import annotations

import json
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

MAIN = "http://127.0.0.1:8010"
RATE = "http://127.0.0.1:8011"
AUTH = "http://127.0.0.1:8012"
NODB = "http://127.0.0.1:8013"
NOMODEL = "http://127.0.0.1:8014"

TEST_API_KEY = "phase6-test-key"
EVIDENCE = Path(__file__).resolve().parents[1] / "docs" / "phase_6" / "evidence"

VALID = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
}

client = httpx.Client(timeout=45.0)

RESULTS: list[dict[str, Any]] = []


def call(
    base: str = MAIN,
    method: str = "GET",
    path: str = "/",
    *,
    json_body: Any = None,
    headers: dict[str, str] | None = None,
    content: bytes | None = None,
) -> httpx.Response:
    return client.request(
        method,
        f"{base}{path}",
        json=json_body,
        headers=headers,
        content=content,
    )


def check(group: str, name: str, fn: Callable[[], str | None]) -> None:
    started = time.perf_counter()
    entry: dict[str, Any] = {"group": group, "name": name}
    try:
        detail = fn()
        entry.update(status="passed", detail=detail or "ok")
    except AssertionError as exc:
        entry.update(status="failed", detail=str(exc) or "assertion failed")
    except Exception as exc:  # network errors etc. must be reported, never swallowed
        entry.update(status="error", detail=f"{type(exc).__name__}: {exc}")
    entry["duration_ms"] = round((time.perf_counter() - started) * 1000, 2)
    RESULTS.append(entry)
    icon = {"passed": "PASS", "failed": "FAIL", "error": "ERR "}[entry["status"]]
    print(f"[{icon}] {group} :: {name} — {entry['detail'][:110]}")


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def expect_status(response: httpx.Response, status: int) -> None:
    expect(
        response.status_code == status,
        f"expected HTTP {status}, got {response.status_code}: {response.text[:300]}",
    )


def expect_error(response: httpx.Response, status: int, code: str) -> dict[str, Any]:
    expect_status(response, status)
    body = response.json()
    expect(body.get("success") is False, f"success flag missing/false expected: {body}")
    expect(isinstance(body.get("error"), dict), f"error envelope missing: {body}")
    expect(body["error"].get("code") == code, f"expected code {code}, got {body['error'].get('code')}")
    expect(bool(body["error"].get("message")), "error message empty")
    expect(bool(body.get("request_id")), "error body has no request_id")
    return body


# --------------------------------------------------------------------------- health & docs
def root_banner() -> str:
    response = call(path="/")
    expect_status(response, 200)
    body = response.json()
    for key in ("service", "version", "documentation", "disclaimer"):
        expect(key in body, f"root payload missing {key}: {sorted(body)}")
    expect(body["documentation"]["openapi"] == "/openapi.json", body["documentation"])
    return f"{body['service']} v{body['version']} ({body['environment']})"


check("health", "GET / returns service banner", root_banner)


def health_payload() -> dict[str, Any]:
    response = call(path="/health")
    expect_status(response, 200)
    body = response.json()
    expect(body["status"] == "ok", f"status={body['status']}")
    expect(body["model"]["loaded"] is True, "model not loaded")
    expect(body["model"]["version"] == "phase3-v1.0.0", body["model"].get("version"))
    expect(body["database"]["status"] == "ok", "database not ok on PG instance")
    expect(body["database"]["dialect"] == "postgresql", body["database"].get("dialect"))
    return f"status=ok dialect=postgresql load={body['model']['load_seconds']}s"


check("health", "GET /health reports loaded model + PostgreSQL", health_payload)


def readiness_payload() -> str:
    response = call(path="/ready")
    expect_status(response, 200)
    body = response.json()
    expect(body["ready"] is True, f"ready={body['ready']}")
    expect("checks" in body, "no checks block")
    return body["message"]


check("health", "GET /ready is ready on a healthy instance", readiness_payload)


def openapi_contract() -> str:
    response = call(path="/openapi.json")
    expect_status(response, 200)
    spec = response.json()
    expected = {
        "/",
        "/health",
        "/ready",
        "/api/v1/predict",
        "/api/v1/predict/explain",
        "/api/v1/airlines",
        "/api/v1/routes",
        "/api/v1/cabins",
        "/api/v1/stops",
        "/api/v1/predictions",
        "/api/v1/predictions/{prediction_id}",
        "/api/v1/model-info",
    }
    actual = set(spec["paths"])
    expect(expected <= actual, f"missing paths: {expected - actual}")
    expect(spec["openapi"].startswith("3."), spec["openapi"])
    return f"{len(actual)} paths, {len(spec['components']['schemas'])} schemas, openapi {spec['openapi']}"


check("health", "OpenAPI documents every implemented path", openapi_contract)


def docs_render() -> str:
    expect_status(call(path="/docs"), 200)
    expect_status(call(path="/redoc"), 200)
    return "swagger + redoc served"


check("health", "Interactive docs served", docs_render)

# --------------------------------------------------------------------------- catalogs
def airlines_catalog() -> str:
    body = call(path="/api/v1/airlines").json()
    expect(body["count"] == 6, f"count={body['count']}")
    expect("IndiGo" in body["airlines"], "IndiGo missing")
    return f"{body['count']} airlines"


check("catalog", "GET /airlines lists the six trained carriers", airlines_catalog)


def routes_catalog() -> str:
    body = call(path="/api/v1/routes").json()
    expect(body["count"] == 30, f"count={body['count']}")
    filtered = call(path="/api/v1/routes", json_body=None, headers=None)
    expect_status(filtered, 200)
    delhi = client.get(f"{MAIN}/api/v1/routes?source_city=Delhi").json()
    expect(delhi["count"] == 5, f"Delhi filter count={delhi['count']}")
    empty = client.get(f"{MAIN}/api/v1/routes?source_city=Delhi&destination_city=Delhi").json()
    expect(empty["count"] == 0, "self-route filter should be empty")
    return f"{body['count']} routes, Delhi filter=5, empty filter handled"


check("catalog", "GET /routes paginates and filters", routes_catalog)


def cabins_catalog() -> str:
    body = call(path="/api/v1/cabins").json()
    expect(body["count"] == 2, f"count={body['count']}")
    widths = {item["cabin"]: item["interval_half_width_inr"] for item in body["cabins"]}
    expect(abs(widths["Economy"] - 1871.15) < 0.01, widths)
    expect(abs(widths["Business"] - 9971.65) < 0.01, widths)
    return f"Economy ±{widths['Economy']}, Business ±{widths['Business']}"


check("catalog", "GET /cabins exposes per-cabin conformal widths", cabins_catalog)


def stops_catalog() -> str:
    body = call(path="/api/v1/stops").json()
    expect(body["stops"] == ["zero", "one", "two_or_more"], body["stops"])
    return "3 stop categories"


check("catalog", "GET /stops lists the three categories", stops_catalog)


def model_info_contract() -> str:
    response = call(path="/api/v1/model-info")
    expect_status(response, 200)
    body = response.json()
    for key in ("name", "version", "dataset", "metrics", "interval", "limitations", "known_weaknesses"):
        expect(key in body, f"missing {key}")
    expect(body["dataset"]["rows"] == 300153, body["dataset"]["rows"])
    expect(abs(body["metrics"]["test"]["mae"] - 2613.2787) < 0.01, body["metrics"]["test"]["mae"])
    expect(abs(body["metrics"]["test"]["r2"] - 0.953121) < 1e-6, body["metrics"]["test"]["r2"])
    leaked = [
        token
        for token in ("/workspace", "postgresql://", "psycopg2", "API_KEY", "sklearn")
        if token in response.text
    ]
    expect(not leaked, f"model-info leaks internals: {leaked}")
    return f"{body['name']} {body['version']}, MAE {body['metrics']['test']['mae']}, R2 {body['metrics']['test']['r2']}"


check("catalog", "GET /model-info matches model artefacts and leaks nothing", model_info_contract)

# --------------------------------------------------------------------------- prediction
def predict_valid() -> str:
    response = call(method="POST", path="/api/v1/predict", json_body=VALID)
    expect_status(response, 200)
    body = response.json()
    prediction = body["prediction"]
    expect(abs(prediction["estimated_fare"] - 3390.58) < 0.01, prediction["estimated_fare"])
    expect(prediction["lower_bound"] < prediction["estimated_fare"] < prediction["upper_bound"], "bounds")
    expect(abs(prediction["lower_bound"] - 1519.43) < 0.01, prediction["lower_bound"])
    expect(abs(prediction["upper_bound"] - 5261.73) < 0.01, prediction["upper_bound"])
    expect(body["model"]["version"] == "phase3-v1.0.0", body["model"])
    expect(body["persisted"] is True, "not persisted on PG instance")
    expect("not a live airline quotation" in body["disclaimer"], "disclaimer missing")
    expect(body["resolved_inputs"]["stops"] == 0, body["resolved_inputs"])
    expect(response.headers.get("x-request-id") == body["request_id"], "request id header/body mismatch")
    return f"fare ₹{prediction['estimated_fare']} bounds [{prediction['lower_bound']}, {prediction['upper_bound']}]"


check("predict", "POST /predict returns the documented schema and value", predict_valid)


def offending_fields(details: dict[str, Any]) -> list[str]:
    """Both error shapes are valid: model errors use details.field, schema errors details.fields[]."""
    fields: list[str] = []
    single = details.get("field")
    if isinstance(single, str):
        fields.append(single)
    multiple = details.get("fields")
    if isinstance(multiple, list):
        fields.extend(
            item["field"] for item in multiple if isinstance(item, dict) and "field" in item
        )
    return fields


def predict_case(name: str, payload: dict[str, Any], code: str, field: str | None = None) -> None:
    def run() -> str:
        body = expect_error(
            call(method="POST", path="/api/v1/predict", json_body=payload), 422, code
        )
        if field:
            fields = offending_fields(body["error"].get("details", {}))
            expect(field in fields, f"expected field '{field}' in {fields or 'no field metadata'}")
        return body["error"]["message"][:90]

    check("predict-validation", name, run)


predict_case("unknown airline rejected", {**VALID, "airline": "Emirates"}, "UNKNOWN_CATEGORY", "airline")
predict_case("unknown origin rejected", {**VALID, "source_city": "Atlantis"}, "UNKNOWN_CATEGORY", "source_city")
predict_case("unknown destination rejected", {**VALID, "destination_city": "Paris"}, "UNKNOWN_CATEGORY", "destination_city")
predict_case("invalid cabin rejected", {**VALID, "cabin": "First"}, "UNKNOWN_CATEGORY", "cabin")
predict_case("invalid stop category rejected", {**VALID, "stops": "five"}, "VALIDATION_ERROR", "stops")
predict_case("identical origin/destination rejected", {**VALID, "destination_city": "Delhi"}, "VALIDATION_ERROR")
predict_case("missing required field rejected", {k: v for k, v in VALID.items() if k != "duration"}, "VALIDATION_ERROR")
predict_case("null duration rejected", {**VALID, "duration": None}, "VALIDATION_ERROR")
predict_case("negative days_left rejected", {**VALID, "days_left": -5}, "VALIDATION_ERROR", "days_left")
predict_case("days_left beyond model support rejected", {**VALID, "days_left": 60}, "OUT_OF_SUPPORT", "days_left")
predict_case("days_left beyond schema rejected", {**VALID, "days_left": 400}, "VALIDATION_ERROR", "days_left")
predict_case("zero duration rejected", {**VALID, "duration": 0}, "VALIDATION_ERROR", "duration")
predict_case("wrong type for duration rejected", {**VALID, "duration": "two hours"}, "VALIDATION_ERROR")
predict_case("unknown extra field rejected", {**VALID, "departure_date": "2026-12-01"}, "VALIDATION_ERROR")


def malformed_json() -> str:
    response = client.post(
        f"{MAIN}/api/v1/predict",
        content=b'{"airline": "IndiGo",',
        headers={"Content-Type": "application/json"},
    )
    body = expect_error(response, 422, "VALIDATION_ERROR")
    return body["error"]["message"][:80]


check("predict-validation", "malformed JSON body rejected", malformed_json)


def wrong_content_type() -> str:
    response = client.post(
        f"{MAIN}/api/v1/predict",
        content=b"airline=IndiGo",
        headers={"Content-Type": "text/plain"},
    )
    expect(
        response.status_code in (415, 422),
        f"expected 415/422 for text/plain, got {response.status_code}",
    )
    return f"HTTP {response.status_code}"


check("predict-validation", "wrong content type rejected", wrong_content_type)


def oversized_body() -> str:
    padding = "x" * 40_000
    response = client.post(
        f"{MAIN}/api/v1/predict",
        content=json.dumps({**VALID, "padding": padding}).encode(),
        headers={"Content-Type": "application/json"},
    )
    body = expect_error(response, 413, "PAYLOAD_TOO_LARGE")
    expect(body["error"]["details"]["limit_bytes"] == 32768, body["error"]["details"])
    return f"rejected {body['error']['details']['received_bytes']} bytes against a 32768-byte cap"


check("predict-validation", "oversized body rejected with 413", oversized_body)


def error_hygiene() -> str:
    response = call(method="POST", path="/api/v1/predict", json_body={**VALID, "airline": "Emirates"})
    text = response.text
    forbidden = ("Traceback", 'File "', "psycopg2", "postgresql://", "/workspace", "sqlalchemy")
    found = [token for token in forbidden if token in text]
    expect(not found, f"error response leaks internals: {found}")
    return "no traceback, SQL, DSN or filesystem paths in the error body"


check("predict-validation", "error responses disclose nothing internal", error_hygiene)


def request_id_echo() -> str:
    trace = "phase6-trace-0001"
    response = call(method="POST", path="/api/v1/predict", json_body=VALID, headers={"X-Request-ID": trace})
    expect_status(response, 200)
    expect(response.headers.get("x-request-id") == trace, "X-Request-ID not echoed")
    expect(response.json()["request_id"] == trace, "body request_id differs from header")
    return f"echoed {trace}"


check("predict", "caller-supplied X-Request-ID is propagated", request_id_echo)


def explanation_additivity() -> str:
    response = call(method="POST", path="/api/v1/predict/explain", json_body={**VALID, "top_k": 12})
    expect_status(response, 200)
    body = response.json()
    reconstructed = (
        body["baseline_fare"] + body["positive_total_inr"] + body["negative_total_inr"]
    )
    delta = abs(reconstructed - body["prediction"]["estimated_fare"])
    expect(delta <= 0.05, f"additivity delta {delta}")
    expect(len(body["contributions"]) == 12, len(body["contributions"]))
    expect(bool(body["methodology"]), "methodology missing")
    expect("not causal" in body["caveat"], body["caveat"])
    directions = {item["direction"] for item in body["contributions"]}
    expect(directions <= {"increases_fare", "decreases_fare"}, directions)
    return (
        f"baseline {body['baseline_fare']:.2f} + {body['positive_total_inr']:.2f} "
        f"{body['negative_total_inr']:.2f} = {reconstructed:.2f} vs {body['prediction']['estimated_fare']:.2f}"
    )


check("explain", "POST /predict/explain is additive within ₹0.05", explanation_additivity)


def explanation_validation() -> str:
    expect_error(
        call(method="POST", path="/api/v1/predict/explain", json_body={**VALID, "top_k": 0}),
        422,
        "VALIDATION_ERROR",
    )
    expect_error(
        call(method="POST", path="/api/v1/predict/explain", json_body={**VALID, "top_k": 21}),
        422,
        "VALIDATION_ERROR",
    )
    expect_error(
        call(method="POST", path="/api/v1/predict/explain", json_body={**VALID, "airline": "Emirates"}),
        422,
        "UNKNOWN_CATEGORY",
    )
    return "top_k bounds and payload validation both enforced"


check("explain", "explain validates top_k and payload", explanation_validation)

# --------------------------------------------------------------------------- history
def history_pagination() -> str:
    first = call(path="/api/v1/predictions?limit=2&offset=0")
    expect_status(first, 200)
    page = first.json()
    for key in ("total", "limit", "offset", "items"):
        expect(key in page, f"missing {key}")
    expect(len(page["items"]) <= 2, "limit ignored")
    if page["total"] > 3:
        second = call(path="/api/v1/predictions?limit=2&offset=2").json()
        ids_a = {item["id"] for item in page["items"]}
        ids_b = {item["id"] for item in second["items"]}
        expect(not (ids_a & ids_b), "pages overlap")
        expect(page["items"][0]["created_at"] >= page["items"][-1]["created_at"], "not newest-first")
    return f"total={page['total']} limit={page['limit']} offset={page['offset']}"


check("history", "GET /predictions paginates newest-first", history_pagination)


def history_bounds() -> str:
    for query in ("limit=0", "limit=201", "offset=-1"):
        response = call(path=f"/api/v1/predictions?{query}")
        expect_status(response, 422)
    far = call(path="/api/v1/predictions?limit=10&offset=1000000")
    expect_status(far, 200)
    expect(far.json()["items"] == [], "far offset should be empty")
    return "limit 0/201 and offset -1 rejected; far offset returns an empty page"


check("history", "history bounds enforced", history_bounds)


def history_item_and_404() -> str:
    page = call(path="/api/v1/predictions?limit=1").json()
    expect(page["items"], "no history rows to fetch")
    record_id = page["items"][0]["id"]
    one = call(path=f"/api/v1/predictions/{record_id}")
    expect_status(one, 200)
    expect(one.json()["id"] == record_id, "wrong record returned")
    missing = call(path="/api/v1/predictions/99999999")
    expect_status(missing, 404)
    expect("No prediction with id" in missing.text, missing.text[:120])
    bad = call(path="/api/v1/predictions/not-an-int")
    expect_status(bad, 422)
    return f"record {record_id} readable, unknown id 404, non-integer id 422"


check("history", "history detail, 404 and invalid id", history_item_and_404)


def history_api_key() -> str:
    expect_error(call(base=AUTH, path="/api/v1/predictions"), 401, "UNAUTHORIZED")
    expect_error(
        call(base=AUTH, path="/api/v1/predictions", headers={"X-API-Key": "wrong"}),
        401,
        "UNAUTHORIZED",
    )
    ok = call(base=AUTH, path="/api/v1/predictions", headers={"X-API-Key": TEST_API_KEY})
    expect_status(ok, 200)
    open_catalog = call(base=AUTH, path="/api/v1/airlines")
    expect_status(open_catalog, 200)
    return "missing/wrong key 401, correct key 200, catalogs stay public"


check("auth", "API key enforced on history only", history_api_key)


def rate_limit_behaviour() -> str:
    statuses = []
    for _ in range(4):
        statuses.append(call(base=RATE, method="POST", path="/api/v1/predict", json_body=VALID))
    expect([r.status_code for r in statuses[:3]] == [200, 200, 200], [r.status_code for r in statuses])
    limited = statuses[3]
    expect_status(limited, 429)
    expect(limited.headers.get("retry-after"), "no Retry-After header")
    body = limited.json()
    expect(body["error"]["code"] == "RATE_LIMITED", body["error"])
    expect(bool(body["request_id"]), "429 response has no request_id")
    expect_status(call(base=RATE, path="/health"), 200)
    return f"3 allowed then 429 (Retry-After {limited.headers['retry-after']}s); /health unaffected"


check("rate-limit", "sliding-window limiter returns 429 with Retry-After", rate_limit_behaviour)

# --------------------------------------------------------------------------- degraded modes
def database_down() -> str:
    health = call(base=NODB, path="/health")
    expect_status(health, 200)
    expect(health.json()["status"] == "degraded", health.json()["status"])
    expect(health.json()["database"]["status"] == "unavailable", health.json()["database"])
    expect_status(call(base=NODB, path="/ready"), 503)
    prediction = call(base=NODB, method="POST", path="/api/v1/predict", json_body=VALID)
    expect_status(prediction, 200)
    body = prediction.json()
    expect(body["persisted"] is False, "persisted should be false without a database")
    expect(any("PERSISTENCE_UNAVAILABLE" in w for w in body["warnings"]), body["warnings"])
    expect_status(call(base=NODB, path="/api/v1/predictions"), 503)
    return "health degraded/200, ready 503, prediction still 200 with persisted=false, history 503"


check("degraded", "database unavailable is survivable and reported", database_down)


def model_down() -> str:
    health = call(base=NOMODEL, path="/health")
    expect_status(health, 200)
    expect(health.json()["model"]["loaded"] is False, health.json()["model"])
    expect_status(call(base=NOMODEL, path="/ready"), 503)
    expect_error(
        call(base=NOMODEL, method="POST", path="/api/v1/predict", json_body=VALID),
        503,
        "MODEL_UNAVAILABLE",
    )
    expect_error(call(base=NOMODEL, path="/api/v1/airlines"), 503, "MODEL_UNAVAILABLE")
    expect_error(call(base=NOMODEL, path="/api/v1/model-info"), 503, "MODEL_UNAVAILABLE")
    return "health 200 degraded, ready 503, predict/catalog/model-info 503 MODEL_UNAVAILABLE"


check("degraded", "model unavailable is reported, not crashed", model_down)


def cors_behaviour() -> str:
    allowed = call(headers={"Origin": "http://localhost:3000"})
    expect(
        allowed.headers.get("access-control-allow-origin") == "http://localhost:3000",
        allowed.headers.get("access-control-allow-origin"),
    )
    denied = call(headers={"Origin": "https://evil.example"})
    expect(not denied.headers.get("access-control-allow-origin"), "disallowed origin was echoed")
    preflight = client.options(
        f"{MAIN}/api/v1/predict",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    expect_status(preflight, 200)
    return "allowed origin echoed, foreign origin omitted, preflight 200"


check("cors", "CORS allowlist behaves", cors_behaviour)

# --------------------------------------------------------------------------- concurrency
def concurrent_predictions() -> str:
    before = call(path="/api/v1/predictions?limit=1").json()["total"]

    def one(index: int) -> tuple[int, str]:
        response = call(method="POST", path="/api/v1/predict", json_body={**VALID, "days_left": 1 + (index % 40)})
        return response.status_code, response.json().get("request_id", "")

    with ThreadPoolExecutor(max_workers=20) as pool:
        outcomes = list(pool.map(one, range(20)))

    codes = [code for code, _ in outcomes]
    expect(codes.count(200) == 20, f"status codes: {codes}")
    ids = [rid for _, rid in outcomes]
    expect(len(set(ids)) == 20, "duplicate request ids under concurrency")
    after = call(path="/api/v1/predictions?limit=1").json()["total"]
    expect(after - before >= 20, f"persisted {after - before} of 20 concurrent predictions")
    return f"20/20 succeeded, {after - before} rows persisted on PostgreSQL"


check("concurrency", "20 concurrent predictions persist with unique ids", concurrent_predictions)

# --------------------------------------------------------------------------- report
def write_reports() -> tuple[int, int, int]:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    passed = [r for r in RESULTS if r["status"] == "passed"]
    failed = [r for r in RESULTS if r["status"] == "failed"]
    errored = [r for r in RESULTS if r["status"] == "error"]

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "targets": {"MAIN": MAIN, "RATE": RATE, "AUTH": AUTH, "NODB": NODB, "NOMODEL": NOMODEL},
        "summary": {"total": len(RESULTS), "passed": len(passed), "failed": len(failed), "errors": len(errored)},
        "results": RESULTS,
    }
    (EVIDENCE / "api_contract_results.json").write_text(json.dumps(payload, indent=2) + "\n")

    suite = ET.Element(
        "testsuite",
        {
            "name": "phase6-api-contract",
            "tests": str(len(RESULTS)),
            "failures": str(len(failed)),
            "errors": str(len(errored)),
            "time": f"{sum(r['duration_ms'] for r in RESULTS) / 1000:.3f}",
        },
    )
    for result in RESULTS:
        case = ET.SubElement(
            suite,
            "testcase",
            {
                "classname": f"phase6.{result['group']}",
                "name": result["name"],
                "time": f"{result['duration_ms'] / 1000:.3f}",
            },
        )
        if result["status"] != "passed":
            failure = ET.SubElement(case, "failure", {"message": result["detail"][:400]})
            failure.text = result["detail"]
        else:
            ET.SubElement(case, "system-out").text = result["detail"]
    ET.ElementTree(suite).write(EVIDENCE / "api_contract_results.xml", encoding="utf-8", xml_declaration=True)

    print("\n" + "=" * 78)
    print(f"TOTAL {len(RESULTS)}  PASSED {len(passed)}  FAILED {len(failed)}  ERRORS {len(errored)}")
    for group in sorted({r["group"] for r in RESULTS}):
        group_results = [r for r in RESULTS if r["group"] == group]
        ok = sum(1 for r in group_results if r["status"] == "passed")
        print(f"  {group:<22} {ok}/{len(group_results)} passed")
    print(f"evidence: {EVIDENCE / 'api_contract_results.json'}")
    return len(passed), len(failed), len(errored)


client.close()
passed, failed, errored = write_reports()
raise SystemExit(0 if failed == 0 and errored == 0 else 1)
