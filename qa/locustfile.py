"""Phase 6 load profile for the SIH26056 FastAPI service.

Run against a warm instance (see qa/run_load.sh), e.g.:

    ./.venv/bin/locust -f qa/locustfile.py --headless -u 10 -r 10 -t 30s \
        --host http://127.0.0.1:8010 --csv docs/phase_6/evidence/load/u10 --only-summary

Weights mirror real traffic: reads dominate, predictions are frequent, the SHAP explanation is the
expensive call and is requested for a minority of estimates (the UI only asks when a user clicks
through).
"""

from __future__ import annotations

import random

from locust import FastHttpUser, between, task

TRIPS = [
    {"airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai", "duration": 2.17, "stops": "zero", "cabin": "Economy"},
    {"airline": "Vistara", "source_city": "Delhi", "destination_city": "Bangalore", "duration": 2.4, "stops": "zero", "cabin": "Economy"},
    {"airline": "Air India", "source_city": "Mumbai", "destination_city": "Chennai", "duration": 1.9, "stops": "one", "cabin": "Business"},
    {"airline": "SpiceJet", "source_city": "Kolkata", "destination_city": "Delhi", "duration": 2.6, "stops": "two_or_more", "cabin": "Economy"},
    {"airline": "IndiGo", "source_city": "Hyderabad", "destination_city": "Bangalore", "duration": 1.2, "stops": "zero", "cabin": "Business"},
]


class AirfareUser(FastHttpUser):
    wait_time = between(0.2, 0.8)

    def _payload(self) -> dict:
        return {**random.choice(TRIPS), "days_left": random.randint(1, 40)}

    @task(4)
    def predict(self) -> None:
        with self.client.post("/api/v1/predict", json=self._payload(), catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"status {response.status_code}")
            elif response.json().get("prediction", {}).get("estimated_fare") is None:
                response.failure("missing estimated_fare")

    @task(1)
    def explain(self) -> None:
        with self.client.post("/api/v1/predict/explain", json=self._payload(), catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"status {response.status_code}")
                return
            body = response.json()
            contributions = body.get("contributions") or []
            if not contributions:
                response.failure("empty contributions")
                return
            # SHAP additivity must hold under load too: baseline + signed sums == estimate.
            rebuilt = body["baseline_fare"] + body["positive_total_inr"] + body["negative_total_inr"]
            if abs(rebuilt - body["prediction"]["estimated_fare"]) > 0.5:
                response.failure(f"additivity drift {abs(rebuilt - body['prediction']['estimated_fare']):.2f}")

    @task(2)
    def catalogs(self) -> None:
        self.client.get("/api/v1/airlines", name="/api/v1/airlines")
        self.client.get("/api/v1/cabins", name="/api/v1/cabins")

    @task(2)
    def history(self) -> None:
        with self.client.get("/api/v1/predictions?limit=25&offset=0", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"status {response.status_code}")

    @task(1)
    def model_info(self) -> None:
        self.client.get("/api/v1/model-info", name="/api/v1/model-info")

    @task(1)
    def health(self) -> None:
        self.client.get("/health", name="/health")
