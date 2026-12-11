"""Phase 25.1 verification-only audit.

Recomputes the disputed numbers from the recorded splits and the served model, and probes the
reliability decision layer. It writes JSON evidence to ``artifacts/phase_25_1/`` and never writes
to ``models/`` or changes any Phase 25 artifact.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from backend.app.ml.experiments.phase24 import data as phase24_data  # noqa: E402
from backend.app.ml.reliability import calibration as calib  # noqa: E402
from backend.app.ml.reliability import metrics  # noqa: E402
from backend.app.ml.reliability.config import (  # noqa: E402
    CALIBRATION_DIR,
    PHASE3_CONFORMAL_PATH,
    PHASE3_MODEL_PATH,
    PHASE3_MODEL_SHA256,
)
from backend.app.services.reliability_service import ReliabilityService  # noqa: E402
from src.models.feature_spec import MODEL_FEATURES  # noqa: E402

OUT = ROOT / "artifacts" / "phase_25_1"
OUT.mkdir(parents=True, exist_ok=True)


def dump(name: str, payload: object) -> None:
    (OUT / name).write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(f"wrote {name}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    # ---------------------------------------------------------------- 1. model integrity
    from src.inference.predict import FarePredictor

    canonical = FarePredictor(PHASE3_MODEL_PATH.parent).predict({
        "airline": "IndiGo", "source_city": "Delhi", "destination_city": "Mumbai",
        "duration": 2.17, "stops": "zero", "days_left": 15, "cabin": "Economy",
    })
    digest = sha256(PHASE3_MODEL_PATH)
    dump("model_integrity.json", {
        "path": "models/phase3/best_model.joblib",
        "sha256": digest,
        "sha256_expected": PHASE3_MODEL_SHA256,
        "sha256_matches": digest == PHASE3_MODEL_SHA256,
        "bytes": PHASE3_MODEL_PATH.stat().st_size,
        "bytes_expected": 8_153_468,
        "canonical_fare": canonical["predicted_fare"],
        "canonical_expected": 3390.58,
        "canonical_matches": abs(float(canonical["predicted_fare"]) - 3390.58) < 0.01,
        "served_interval": [canonical.get("interval_lower"), canonical.get("interval_upper")],
        "served_half_width": round(
            (float(canonical["interval_upper"]) - float(canonical["interval_lower"])) / 2, 4),
        "phase3_conformal_half_width_by_cabin": json.loads(
            PHASE3_CONFORMAL_PATH.read_text(encoding="utf-8"))["half_width_by_cabin"],
    })

    # ---------------------------------------------------------------- data + predictions
    bundle = phase24_data.prepare()
    train = bundle["frames"]["train"]
    validation = bundle["frames"]["validation"]
    test = bundle["frames"]["test"]
    pipeline = joblib.load(PHASE3_MODEL_PATH)
    predictions = {}
    for name, frame in (("train", train), ("validation", validation), ("test", test)):
        predictions[name] = {
            "pred": np.asarray(pipeline.predict(frame[MODEL_FEATURES]), dtype=float),
            "y": frame["price"].to_numpy(float),
        }
    route = {name: (f["source_city"].astype(str) + "-" + f["destination_city"].astype(str))
             .to_numpy(object) for name, f in
             (("train", train), ("validation", validation), ("test", test))}
    cabin = {name: f["class"].astype(str).to_numpy(object) for name, f in
             (("train", train), ("validation", validation), ("test", test))}

    # ---------------------------------------------------------------- 2. HB populations
    hb = {}
    for name in ("train", "validation", "test"):
        mask = route[name] == "Hyderabad-Bangalore"
        bus = mask & (cabin[name] == "Business")
        eco = mask & (cabin[name] == "Economy")
        hb[name] = {
            "rows_total": int(mask.sum()),
            "business": int(bus.sum()),
            "economy": int(eco.sum()),
            "business_plus_economy": int(bus.sum() + eco.sum()),
            "categories": sorted(np.unique(cabin[name][mask]).tolist()),
        }
    conformal = json.loads(PHASE3_CONFORMAL_PATH.read_text(encoding="utf-8"))
    width = conformal["half_width_by_cabin"]
    global_mae = float(metrics.metric_row(predictions["test"]["y"], predictions["test"]["pred"])["mae"])

    def segment(frame_name: str, mask: np.ndarray) -> dict[str, object]:
        y = predictions[frame_name]["y"][mask]
        pred = predictions[frame_name]["pred"][mask]
        widths = np.array([width[c] for c in cabin[frame_name][mask]], dtype=float)
        row = metrics.metric_row(y, pred, half_width=widths, global_mae=global_mae)
        row["population"] = f"{frame_name} split, Hyderabad-Bangalore"
        return row

    test_mask = route["test"] == "Hyderabad-Bangalore"
    test_bus = test_mask & (cabin["test"] == "Business")
    hb["recomputed_all_cabins_test"] = segment("test", test_mask)
    hb["recomputed_business_test"] = segment("test", test_bus)
    hb["directionality"] = {
        "Hyderabad-Bangalore_test_rows": int(test_mask.sum()),
        "Bangalore-Hyderabad_test_rows": int((route["test"] == "Bangalore-Hyderabad").sum()),
        "note": "directional routes are separate segments; only Hyderabad-Bangalore is the weak one",
    }
    hb["phase3_documented"] = {"n": 1450, "mae": 10503.19, "bias": 10170.18,
                               "population": "test split, all cabins"}
    hb["phase25_documented"] = {"all_cabins_n": 1450, "business_n": 979}
    dump("hb_population.json", hb)

    # ---------------------------------------------------------------- 3. calibration reconciliation
    abs_val = np.abs(predictions["validation"]["pred"] - predictions["validation"]["y"])
    abs_test = np.abs(predictions["test"]["pred"] - predictions["test"]["y"])
    study = calib.study(
        {str(c): abs_val[cabin["validation"] == c] for c in np.unique(cabin["validation"])},
        {str(c): abs_test[cabin["test"] == c] for c in np.unique(cabin["test"])},
        levels=(0.80, 0.90, 0.95),
    )
    p25 = json.loads((CALIBRATION_DIR / "conformal_v1.json").read_text(encoding="utf-8"))
    reconciliation = {
        "phase3_artifact": {
            "path": "models/phase3/conformal.json",
            "half_width_by_cabin": conformal["half_width_by_cabin"],
            "nominal_coverage": conformal["nominal_coverage"],
            "quantile_level_used": conformal["quantile_level_used"],
            "calibration_split": conformal["calibration_split"],
            "evaluation_split": conformal["evaluation_split"],
            "n_calibration": conformal["n_calibration"],
            "n_evaluation": conformal["n_evaluation"],
        },
        "phase25_artifact": {
            "path": "models/phase25/calibration/conformal_v1.json",
            "half_width_by_cabin": {
                cabin: p25["study"]["by_cabin"][cabin]["levels"]["0.80"]["half_width_inr"]
                for cabin in p25["study"]["by_cabin"]
            },
            "quantile_convention": "ceil((n+1)*level)/n index",
            "calibration_split": p25["calibration_split"],
            "evaluation_split": p25["evaluation_split"],
        },
        "recomputed_now": {
            cabin: {
                label: block["levels"][label]["half_width_inr"]
                for label in ("0.80", "0.90", "0.95")
            } for cabin, block in study["by_cabin"].items()
        },
        "delta_phase25_minus_phase3": {
            cabin: round(p25["study"]["by_cabin"][cabin]["levels"]["0.80"]["half_width_inr"]
                         - conformal["half_width_by_cabin"][cabin], 4)
            for cabin in p25["study"]["by_cabin"]
        },
        "documents_quoting_5232": [
            {"path": "docs/phase_25/01_BASELINE_AUDIT.md",
             "role": "flags the stale figure, does not use it"},
            {"path": "docs/phase_25/06_CONFORMAL_CALIBRATION.md",
             "role": "documents the discrepancy"},
        ],
        "note": (
            "The 5,232 figure appears in older Phase 3 narrative notes only; it is absent from "
            "models/phase3/conformal.json and from every served interval."
        ),
    }
    dump("calibration_reconciliation.json", reconciliation)

    # ---------------------------------------------------------------- 4. business coverage analysis
    business = {}
    for level_num, level_label in ((0.80, "0.80"), (0.90, "0.90"), (0.95, "0.95")):
        block = study["by_cabin"]["Business"]["levels"][level_label]
        w = block["half_width_inr"]
        residuals = abs_test[cabin["test"] == "Business"]
        within = residuals <= w
        trim = residuals <= np.quantile(residuals, 0.99)
        business[level_label] = {
            "half_width_inr": w,
            "coverage_pct": round(float(within.mean() * 100), 2),
            "coverage_pct_excluding_top_1pct_residuals": round(
                float(within[trim].mean() * 100), 2),
            "share_within_2x_width_pct": round(float((residuals <= 2 * w).mean() * 100), 2),
            "residual_p50": round(float(np.quantile(residuals, 0.50)), 2),
            "residual_p90": round(float(np.quantile(residuals, 0.90)), 2),
            "residual_p99": round(float(np.quantile(residuals, 0.99)), 2),
            "residual_max": round(float(residuals.max()), 2),
            "nominal_pct": level_num * 100,
        }
    # per-route coverage dispersion for Business
    business_routes = []
    for group in sorted(set(route["test"])):
        mask = (route["test"] == group) & (cabin["test"] == "Business")
        if int(mask.sum()) < 30:
            continue
        rows = abs_test[mask]
        business_routes.append({
            "route": group, "n": int(mask.sum()),
            "coverage_pct": round(float((rows <= width["Business"]).mean() * 100), 2),
            "median_abs_error": round(float(np.median(rows)), 2),
        })
    business_routes.sort(key=lambda item: item["coverage_pct"])
    business["per_route"] = business_routes
    business["route_coverage_range"] = [business_routes[0], business_routes[-1]]
    # calibration vs test residual level for Business
    business["calibration_vs_test"] = {
        "validation_n": int((cabin["validation"] == "Business").sum()),
        "test_n": int((cabin["test"] == "Business").sum()),
        "validation_median_abs": round(float(np.median(abs_val[cabin["validation"] == "Business"])), 2),
        "test_median_abs": round(float(np.median(abs_test[cabin["test"] == "Business"])), 2),
        "validation_p99_abs": round(float(np.quantile(abs_val[cabin["validation"] == "Business"], 0.99)), 2),
        "test_p99_abs": round(float(np.quantile(abs_test[cabin["test"] == "Business"], 0.99)), 2),
    }
    dump("business_coverage.json", business)

    # ---------------------------------------------------------------- 5. decision audit
    service = ReliabilityService(ROOT / "artifacts" / "phase_25", CALIBRATION_DIR)
    cases = {
        "benchmark_economy": {"airline": "IndiGo", "source_city": "Delhi",
                              "destination_city": "Mumbai", "duration": 2.17, "stops": "zero",
                              "days_left": 15, "cabin": "Economy"},
        "hb_business_indigo": {"airline": "IndiGo", "source_city": "Hyderabad",
                               "destination_city": "Bangalore", "duration": 1.5,
                               "stops": "zero", "days_left": 15, "cabin": "Business"},
        "hb_business_air_india": {"airline": "Air India", "source_city": "Hyderabad",
                                  "destination_city": "Bangalore", "duration": 1.5,
                                  "stops": "zero", "days_left": 15, "cabin": "Business"},
        "hb_economy_indigo": {"airline": "IndiGo", "source_city": "Hyderabad",
                              "destination_city": "Bangalore", "duration": 1.5,
                              "stops": "zero", "days_left": 15, "cabin": "Economy"},
        "rare_pair_vistara_hb": {"airline": "Vistara", "source_city": "Hyderabad",
                                 "destination_city": "Bangalore", "duration": 1.5,
                                 "stops": "zero", "days_left": 15, "cabin": "Economy"},
        # No ordered city pair is missing from training (30 of 30), so an unseen route can only be
        # produced with an unseen city, which the predictor rejects as schema-invalid (422).
        "unseen_city": {"airline": "IndiGo", "source_city": "Pune",
                        "destination_city": "Delhi", "duration": 1.2, "stops": "zero",
                        "days_left": 3, "cabin": "Economy"},
        "unsupported_airline": {"airline": "Emirates", "source_city": "Delhi",
                                "destination_city": "Mumbai", "duration": 2.0,
                                "stops": "zero", "days_left": 15, "cabin": "Economy"},
        "extreme_duration": {"airline": "IndiGo", "source_city": "Delhi",
                             "destination_city": "Mumbai", "duration": 40.0,
                             "stops": "zero", "days_left": 15, "cabin": "Economy"},
        "unusual_days_left": {"airline": "IndiGo", "source_city": "Delhi",
                              "destination_city": "Mumbai", "duration": 2.17,
                              "stops": "zero", "days_left": 1, "cabin": "Economy"},
    }
    decisions_out = {}
    for name, clean in cases.items():
        assessment = service.assess(clean, fare=4000.0)
        decisions_out[name] = {
            "input": clean,
            "category": assessment["reliability_category"],
            "fallback": assessment["fallback"]["outcome"],
            "segment": assessment["segment"],
            "ood": {"is_ood": assessment["ood"]["is_ood"],
                    "highest": assessment["ood"]["highest_severity"],
                    "kinds": assessment["ood"]["by_kind"]},
            "calibration_status": assessment["calibration_status"],
            "half_width": (assessment["prediction_interval"] or {}).get("half_width_inr"),
            "explanation": assessment["explanation"],
        }

    # Scan every route_airline_cabin slice on a weak route to prove no HIGH leaks through.
    route_rows = {r["group"]: r for r in json.loads(
        (ROOT / "artifacts/phase_25/segments/route.json").read_text(encoding="utf-8"))["rows"]}
    weak_routes = {g for g, r in route_rows.items() if r["reliability_status"] == "weak"}
    slice_rows = json.loads(
        (ROOT / "artifacts/phase_25/segments/route_airline_cabin.json")
        .read_text(encoding="utf-8"))["rows"]
    leaks = []
    for row in slice_rows:
        route_id = str(row["group"]).split("|")[0]
        if route_id not in weak_routes:
            continue
        if row["reliability_category"] == "HIGH":
            leaks.append({"group": row["group"], "n": row["n"], "mae": row["mae"],
                          "bias": row["mean_residual"],
                          "route_category": route_rows[route_id]["reliability_category"]})
    categories_by_weak_route = {}
    for row in slice_rows:
        route_id = str(row["group"]).split("|")[0]
        if route_id in weak_routes:
            categories_by_weak_route.setdefault(route_id, {}).setdefault(
                row["reliability_category"], []).append(row["group"])
    intervals = {}
    for cabin, fare in (("Economy", 3390.58), ("Business", 40_000.0)):
        clean = {**cases["benchmark_economy"], "cabin": cabin}
        direct = service.assess(clean, fare)["prediction_interval"]
        served = service.assess(clean, fare, served_interval={
            "lower": round(fare - conformal["half_width_by_cabin"][cabin], 2),
            "upper": round(fare + conformal["half_width_by_cabin"][cabin], 2),
        })["prediction_interval"]
        intervals[cabin] = {
            "phase25_width": direct["half_width_inr"],
            "served_width": served["half_width_inr"],
            "source_direct": direct["source"],
            "source_served": served["source"],
            "delta_inr": round(served["half_width_inr"] - direct["half_width_inr"], 4),
        }
    decisions_out["_interval_consistency"] = intervals
    decisions_out["_unreachable_fallbacks"] = {
        "INSUFFICIENT_ROUTE_EVIDENCE": (
            "every one of the 30 recorded routes has at least 30 test rows, so with this corpus the "
            "branch is unreachable; it remains for datasets where a route is thin"
        ),
        "UNSUPPORTED_INPUT": (
            "schema-invalid input is rejected by the predictor with 422 before any assessment; the "
            "outcome exists for direct service callers"
        ),
    }
    decisions_out["_weak_route_slice_scan"] = {
        "weak_routes": sorted(weak_routes),
        "slices_evaluated": sum(1 for row in slice_rows
                                if str(row["group"]).split("|")[0] in weak_routes),
        "high_slices": leaks,
        "high_slices_with_weak_route_context": [
            row for row in leaks if row["route_category"] == "LOW"
        ],
        "categories_by_weak_route": {
            route_id: {cat: len(groups) for cat, groups in cats.items()}
            for route_id, cats in categories_by_weak_route.items()
        },
    }
    dump("decisions_audit.json", decisions_out)

    print("\nHB test:", hb["recomputed_all_cabins_test"]["n"], "/ business:",
          hb["recomputed_business_test"]["n"])
    print("coverage business 80:", business["0.80"]["coverage_pct"])
    print("weak-route HIGH slices:", len(leaks))
    print("categories:", {k: v["category"] for k, v in decisions_out.items()
                          if not k.startswith("_")})


if __name__ == "__main__":
    main()
