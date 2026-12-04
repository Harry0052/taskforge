"""Run the real TaskForge engine on the shipped Banking77 task and write the demo's data.

Output: demo/public/data/results.json. Nothing in it is typed by hand: quality, intervals,
calibration and crossover volumes come from `taskforge.analyze`, and the browser's
live calculator is checked against the crossovers recorded here.

Usage: python scripts/build_demo_data.py [output.json]
"""

from __future__ import annotations

import copy
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from taskforge.analyze import analyze_documents  # noqa: E402
from taskforge.validate import (  # noqa: E402
    load_json_object,
    validate_costs,
    validate_dataset,
    validate_trace,
)

BANK = ROOT / "src" / "taskforge" / "data" / "banking"
MODELS = ("gpt-4o-mini", "gpt-3.5-turbo", "gpt-4o")
REVIEW_PRICES = ("0.25000000", "0.50000000", "1.00000000", "2.00000000")
DEFAULT_REVIEW = "0.50000000"


def crossover_for(dataset, trace, costs, review: str) -> dict:
    variant = copy.deepcopy(costs)
    for side in ("baseline", "specialist"):
        variant[side]["review_cost_per_item"] = type(costs[side]["review_cost_per_item"])(review)
    result = analyze_documents(dataset, trace, variant)
    cross = result["costs"]["crossover"]
    return {
        "review": review,
        "outcome": cross["outcome"],
        "equality": cross["equality_requests"],
        "firstStrictSaving": cross["first_strict_saving_request"],
    }


def per_label(metrics: dict) -> list[dict]:
    return [
        {
            "label": row["label"],
            "support": row["support"],
            "recall": row["recall"],
            "precision": row["precision"],
            "f1": row["f1"],
        }
        for row in metrics["per_label"]
    ]


def main() -> int:
    out = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else ROOT / "demo" / "public" / "data" / "results.json"
    )
    manifest = json.loads((BANK / "manifest.json").read_text())
    dataset = validate_dataset(load_json_object(BANK / "dataset.json"))
    items: list[dict] = []
    models: list[dict] = []
    for name in MODELS:
        trace = validate_trace(load_json_object(BANK / "traces" / f"{name}.json"), dataset)
        costs = validate_costs(load_json_object(BANK / "costs" / f"{name}-review-050.json"))
        result = analyze_documents(dataset, trace, costs)
        if not items:
            items = [
                {
                    "id": row["item_id"],
                    "text": row["text"],
                    "gold": row["gold"],
                    "specialist": row["specialist_label"],
                    "confidence": row["specialist_confidence"],
                }
                for row in result["items"]
            ]
        general = result["models"]["general"]
        specialist = result["models"]["specialist"]
        latencies = [row["wall_time_ms"] for row in trace["results"]]
        n = general["metrics"]["evaluated_items"]
        missed = lambda status: sum(  # noqa: E731
            c for s, c in status.items() if s != "scored"
        )
        models.append(
            {
                "id": name,
                "name": trace["model"]["name"],
                "revision": trace["model"]["revision"],
                "provider": trace["model"]["provider"],
                "run": trace["run"]["randomness"],
                "quality": {
                    "specialist": {
                        "macroF1": specialist["metrics"]["macro_f1"],
                        "perLabel": per_label(specialist["metrics"]),
                        "statusCounts": specialist["metrics"]["status_counts"],
                    },
                    "general": {
                        "macroF1": general["metrics"]["macro_f1"],
                        "perLabel": per_label(general["metrics"]),
                        "statusCounts": general["metrics"]["status_counts"],
                    },
                    "gate": result["quality_gate"],
                },
                "general": [
                    {"label": r["output_label"], "status": r["scoring_status"]}
                    for r in trace["results"]
                ],
                "cost": {
                    "evaluatedItems": n,
                    "baselineInference": str(costs["baseline"]["inference_cost_per_request"]),
                    "specialistInference": str(costs["specialist"]["inference_cost_per_request"]),
                    "baselineFixed": str(costs["baseline"]["fixed_cost"]),
                    "specialistFixed": str(costs["specialist"]["fixed_cost"]),
                    "specialistComponents": {
                        k: str(v) for k, v in costs["specialist"]["components"].items()
                    },
                    "baselineMissed": missed(general["metrics"]["status_counts"]),
                    "specialistMissed": missed(specialist["metrics"]["status_counts"]),
                    "defaultReview": DEFAULT_REVIEW,
                    "forecastVolume": costs["forecast_volume"],
                    "horizon": costs["horizon"],
                    "pythonCrossovers": [
                        crossover_for(dataset, trace, costs, price) for price in REVIEW_PRICES
                    ],
                },
                "measured": {
                    "generalMedianMs": round(statistics.median(latencies), 1),
                    "generalMeanMs": round(statistics.fmean(latencies), 1),
                    "generalTotalMs": trace["run"]["wall_time_ms_total"],
                    "note": "HELM inference_runtime of the hosted API call: network and queueing "
                    "included, hardware unknown.",
                },
                "evidence": result["evidence"],
                "timings": result["timings"],
            }
        )
    labels = list(dataset["label_set"])
    payload = {
        "generatedBy": "scripts/build_demo_data.py (taskforge.analyze on the committed banking files)",
        "task": dataset["task_id"],
        "labels": labels,
        "splits": manifest["split_counts"],
        "trainRowsDroppedForOverlap": manifest["train_rows_dropped_for_eval_overlap"],
        "sources": manifest["sources"],
        "items": items,
        "models": models,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n")
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
