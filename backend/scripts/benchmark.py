"""Measure the running API. No numbers are invented: everything printed comes from real requests.

Usage:
    BASE_URL=http://127.0.0.1:8000 ./.venv/bin/python -m backend.scripts.benchmark

Writes reports/phase4/benchmark.json and prints a summary table.
"""

from __future__ import annotations

import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

BASE_URL = __import__("os").environ.get("BASE_URL", "http://127.0.0.1:8000")
OUT = Path(__file__).resolve().parents[2] / "reports" / "phase4" / "benchmark.json"

PAYLOAD = {
    "airline": "IndiGo",
    "source_city": "Delhi",
    "destination_city": "Mumbai",
    "duration": 2.17,
    "stops": "zero",
    "days_left": 15,
    "cabin": "Economy",
}


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, round((pct / 100) * (len(ordered) - 1))))
    return ordered[index]


def timed(client: httpx.Client, method: str, path: str, **kwargs) -> tuple[float, int]:
    started = time.perf_counter()
    response = client.request(method, f"{BASE_URL}{path}", **kwargs)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return elapsed_ms, response.status_code


def summarise(label: str, latencies: list[float], statuses: list[int], wall_seconds: float) -> dict:
    ok = sum(1 for status in statuses if status < 400)
    return {
        "endpoint": label,
        "requests": len(latencies),
        "successful": ok,
        "mean_ms": round(statistics.fmean(latencies), 2),
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "max_ms": round(max(latencies), 2),
        "requests_per_second": round(len(latencies) / wall_seconds, 2) if wall_seconds else None,
    }


def main() -> int:
    results: dict = {"base_url": BASE_URL}
    with httpx.Client(timeout=30.0) as client:
        ready = client.get(f"{BASE_URL}/ready")
        results["ready_status"] = ready.status_code
        if ready.status_code != 200:
            print(f"service not ready: {ready.status_code} {ready.text[:300]}")
            return 1

        for _ in range(5):  # warm-up: first prediction pays one-off import/plan costs
            client.post(f"{BASE_URL}/api/v1/predict", json=PAYLOAD)

        # --- health ---------------------------------------------------------
        lat, stat = [], []
        start = time.perf_counter()
        for _ in range(30):
            ms, status = timed(client, "GET", "/health")
            lat.append(ms)
            stat.append(status)
        results["health"] = summarise("GET /health", lat, stat, time.perf_counter() - start)

        # --- prediction (sequential) ---------------------------------------
        lat, stat = [], []
        start = time.perf_counter()
        for _ in range(200):
            ms, status = timed(client, "POST", "/api/v1/predict", json=PAYLOAD)
            lat.append(ms)
            stat.append(status)
        wall = time.perf_counter() - start
        results["predict_sequential"] = summarise(
            "POST /api/v1/predict (sequential)", lat, stat, wall
        )

        # --- prediction (concurrent) ---------------------------------------
        def one_prediction() -> tuple[float, int]:
            with httpx.Client(timeout=30.0) as worker_client:
                return timed(worker_client, "POST", "/api/v1/predict", json=PAYLOAD)

        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(lambda _: one_prediction(), range(160)))
        wall = time.perf_counter() - start
        results["predict_concurrent"] = summarise(
            "POST /api/v1/predict (8 concurrent clients)",
            [ms for ms, _ in outcomes],
            [status for _, status in outcomes],
            wall,
        )

        # --- explanation cold (unique inputs) ------------------------------
        lat, stat = [], []
        start = time.perf_counter()
        for days in range(1, 6):
            ms, status = timed(
                client,
                "POST",
                "/api/v1/predict/explain",
                json={**PAYLOAD, "days_left": days, "top_k": 8},
            )
            lat.append(ms)
            stat.append(status)
        results["explain_cold"] = summarise(
            "POST /api/v1/predict/explain (cold)", lat, stat, time.perf_counter() - start
        )

        # --- explanation warm (identical input, served from cache) ----------
        warm_payload = {**PAYLOAD, "days_left": 1, "top_k": 8}
        lat, stat = [], []
        start = time.perf_counter()
        for _ in range(30):
            ms, status = timed(client, "POST", "/api/v1/predict/explain", json=warm_payload)
            lat.append(ms)
            stat.append(status)
        results["explain_warm"] = summarise(
            "POST /api/v1/predict/explain (cached)", lat, stat, time.perf_counter() - start
        )

        # --- history query --------------------------------------------------
        lat, stat = [], []
        start = time.perf_counter()
        for _ in range(30):
            ms, status = timed(client, "GET", "/api/v1/predictions?limit=50")
            lat.append(ms)
            stat.append(status)
        results["history"] = summarise(
            "GET /api/v1/predictions?limit=50", lat, stat, time.perf_counter() - start
        )

        # --- model-info / catalog -------------------------------------------
        lat, stat = [], []
        start = time.perf_counter()
        for _ in range(30):
            ms, status = timed(client, "GET", "/api/v1/model-info")
            lat.append(ms)
            stat.append(status)
        results["model_info"] = summarise(
            "GET /api/v1/model-info", lat, stat, time.perf_counter() - start
        )

        body = client.post(f"{BASE_URL}/api/v1/predict", json=PAYLOAD).json()
        results["sample_prediction"] = {
            "fare": body["prediction"]["estimated_fare"],
            "lower": body["prediction"]["lower_bound"],
            "upper": body["prediction"]["upper_bound"],
            "persisted": body["persisted"],
        }
        results["history_total"] = (
            client.get(f"{BASE_URL}/api/v1/predictions?limit=1").json().get("total")
        )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2))

    header = (
        f"{'endpoint':46s} {'n':>4s} {'mean':>8s} {'p50':>8s} {'p95':>8s} {'max':>8s} {'req/s':>8s}"
    )
    print(header)
    print("-" * len(header))
    for key in (
        "health",
        "predict_sequential",
        "predict_concurrent",
        "explain_cold",
        "explain_warm",
        "history",
        "model_info",
    ):
        block = results[key]
        print(
            f"{block['endpoint']:46s} {block['requests']:>4d} {block['mean_ms']:>8.2f} "
            f"{block['p50_ms']:>8.2f} {block['p95_ms']:>8.2f} {block['max_ms']:>8.2f} "
            f"{block['requests_per_second']:>8.1f}"
        )
    print()
    print("sample prediction:", results["sample_prediction"])
    print("history rows:", results["history_total"])
    print("written:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
