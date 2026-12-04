"""Download the pinned open sources and rebuild the banking-intent task files.

Usage:
    python scripts/fetch_data.py            # download (if needed), verify SHA-256, build
    python scripts/fetch_data.py --check    # build into a temp dir and compare with the repo
    python scripts/fetch_data.py --update-lock   # maintainers only: re-pin SHA-256 values

Raw downloads go to data/raw/ (git-ignored). Everything written under
src/taskforge/data/banking/ is derived from them and committed, so the demo and the
tests run offline. Every raw file is verified against data/sources.lock.json.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
import sys
import tempfile
import urllib.parse
import urllib.request
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from taskforge.validate import BANKING_LABELS, BANKING_TASK_ID  # noqa: E402

RAW = ROOT / "data" / "raw"
LOCK = ROOT / "data" / "sources.lock.json"
OUT = ROOT / "src" / "taskforge" / "data" / "banking"

B77_COMMIT = "57ec275d8078af65b7731c2a98be812d844a6d6b"
B77_BASE = (
    f"https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/{B77_COMMIT}/banking_data"
)
LITELLM_COMMIT = "d81f64696da67d3f02e02ff9430b6dc9bcb75f49"
LITELLM_URL = (
    f"https://raw.githubusercontent.com/BerriAI/litellm/{LITELLM_COMMIT}/"
    "model_prices_and_context_window.json"
)
HELM_BASE = "https://storage.googleapis.com/crfm-helm-public/finance/benchmark_output/runs/v1.0.0"

# HELM run name -> (display name, revision, LiteLLM price key)
MODELS: dict[str, tuple[str, str, str]] = {
    "openai_gpt-4o-mini-2024-07-18": ("gpt-4o-mini", "2024-07-18", "gpt-4o-mini-2024-07-18"),
    "openai_gpt-3.5-turbo-0125": ("gpt-3.5-turbo", "0125", "gpt-3.5-turbo-0125"),
    "openai_gpt-4o-2024-05-13": ("gpt-4o", "2024-05-13", "gpt-4o-2024-05-13"),
}
DEFAULT_MODEL = "openai_gpt-4o-mini-2024-07-18"
HELM_FILES = ("display_predictions.json", "instances.json", "run_spec.json")

SPECIALIST_CPU_COST = "0.00000050"  # analyst-supplied, see docs/data-sources.md
ENGINEERING_COST = "600.00000000"  # analyst-supplied: 8 h at 75 USD per hour
TRAIN_ROWS_PER_VALIDATION = 5  # one family in five goes to validation


def sources() -> dict[str, str]:
    """Map relative raw path -> canonical URL."""
    found = {
        "banking77/train.csv": f"{B77_BASE}/train.csv",
        "banking77/test.csv": f"{B77_BASE}/test.csv",
        "banking77/LICENSE": (
            f"https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/"
            f"{B77_COMMIT}/LICENSE"
        ),
        "litellm/model_prices_and_context_window.json": LITELLM_URL,
    }
    for run in MODELS:
        for name in HELM_FILES:
            quoted = urllib.parse.quote(f"banking77:model={run}", safe=":=")
            found[f"helm/{run}/{name}"] = f"{HELM_BASE}/{quoted}/{name}"
    return found


def sha256_bytes(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "taskforge-fetch-data"})
    with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310
        return response.read()


def ensure_raw(update_lock: bool) -> dict[str, str]:
    lock = json.loads(LOCK.read_text()) if LOCK.exists() else {}
    digests: dict[str, str] = {}
    for rel, url in sorted(sources().items()):
        path = RAW / rel
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(download(url))
        digest = sha256_bytes(path.read_bytes())
        expected = lock.get(rel, {}).get("sha256")
        if not update_lock and digest != expected:
            raise SystemExit(f"SHA-256 mismatch for {rel}: got {digest}, locked {expected}")
        digests[rel] = digest
    if update_lock:
        document = {
            rel: {"url": url, "sha256": digests[rel]} for rel, url in sorted(sources().items())
        }
        LOCK.parent.mkdir(parents=True, exist_ok=True)
        LOCK.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n")
    return digests


def normalize(text: str) -> str:
    return " ".join("".join(c if c.isalnum() else " " for c in text.lower()).split())


def family_of(text: str) -> str:
    return "fam-" + hashlib.sha256(normalize(text).encode()).hexdigest()[:12]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def q8(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_EVEN), "f")


def build_dataset() -> tuple[dict, list[dict], dict]:
    train = read_csv(RAW / "banking77" / "train.csv")
    test = read_csv(RAW / "banking77" / "test.csv")
    labels = set(BANKING_LABELS)
    n_train = len(train)
    instances = json.loads((RAW / "helm" / DEFAULT_MODEL / "instances.json").read_text())
    evaluation: list[dict] = []
    helm_ids: dict[str, str] = {}
    for inst in instances:
        gold = inst["references"][0]["output"]["text"]
        if gold not in labels:
            continue
        row_index = int(inst["id"][2:]) - n_train
        row = test[row_index]
        if row["text"] != inst["input"]["text"] or row["category"] != gold:
            raise SystemExit(f"HELM instance {inst['id']} does not match test.csv row {row_index}")
        item_id = f"b77-test-{row_index:05d}"
        helm_ids[item_id] = inst["id"]
        evaluation.append(
            {
                "item_id": item_id,
                "text": row["text"],
                "label": gold,
                "template_family": family_of(row["text"]),
                "split": "evaluation",
            }
        )
    eval_families = {item["template_family"] for item in evaluation}
    kept: list[dict] = []
    dropped = 0
    for index, row in enumerate(train):
        if row["category"] not in labels:
            continue
        family = family_of(row["text"])
        if family in eval_families:
            dropped += 1
            continue
        bucket = int(family[4:], 16) % TRAIN_ROWS_PER_VALIDATION
        kept.append(
            {
                "item_id": f"b77-train-{index:05d}",
                "text": row["text"],
                "label": row["category"],
                "template_family": family,
                "split": "validation" if bucket == 0 else "train",
            }
        )
    evaluation.sort(key=lambda item: item["item_id"])
    items = kept + evaluation
    dataset = {
        "schema_version": "1.0.0",
        "task_id": BANKING_TASK_ID,
        "task_schema_version": "1.0.0",
        "label_set": list(BANKING_LABELS),
        "items": items,
    }
    notes = {"train_rows_dropped_for_eval_overlap": dropped}
    return dataset, evaluation, {"helm_ids": helm_ids, **notes}


def build_trace(run: str, evaluation: list[dict], helm_ids: dict[str, str]) -> dict:
    name, revision, _ = MODELS[run]
    predictions = {
        row["instance_id"]: row
        for row in json.loads((RAW / "helm" / run / "display_predictions.json").read_text())
    }
    spec = json.loads((RAW / "helm" / run / "run_spec.json").read_text())["adapter_spec"]
    results = []
    total_ms = 0.0
    for item in evaluation:
        row = predictions[helm_ids[item["item_id"]]]
        raw_label = row["predicted_text"].strip()
        wall_ms = round(row["stats"]["inference_runtime"] * 1000.0, 3)
        total_ms += wall_ms
        if not raw_label:
            status, label = "no_result", None
        elif raw_label in BANKING_LABELS:
            status, label = "scored", raw_label
        else:
            # An answer outside the four-label dictionary (a valid or invalid 77-way label)
            # cannot route the request, so it is recorded as an abstention and stays counted.
            status, label = "abstain", None
        results.append(
            {
                "item_id": item["item_id"],
                "output_label": label,
                "timeout": False,
                "scoring_status": status,
                "wall_time_ms": wall_ms,
                "confidence": None,
            }
        )
    return {
        "schema_version": "1.0.0",
        "task_id": BANKING_TASK_ID,
        "task_schema_version": "1.0.0",
        "model": {
            "name": name,
            "revision": revision,
            "provider": "openai (recorded by Stanford CRFM HELM finance v1.0.0)",
            "hardware": "hosted API; hardware not disclosed",
        },
        "run": {
            "seed": 0,
            "started_at": "not recorded in HELM public output",
            "host": "Stanford CRFM HELM run banking77 v1.0.0",
            "wall_time_ms_total": round(total_ms, 3),
            "randomness": (
                f"temperature {spec['temperature']}, max_tokens {spec['max_tokens']}, "
                f"{spec['max_train_instances']} in-context examples; 77-way prompt"
            ),
        },
        "results": results,
    }


def token_means(run: str, helm_ids: dict[str, str]) -> tuple[Decimal, Decimal]:
    predictions = {
        row["instance_id"]: row
        for row in json.loads((RAW / "helm" / run / "display_predictions.json").read_text())
    }
    chosen = [predictions[hid]["stats"] for hid in helm_ids.values()]
    prompt = statistics.fmean(s["num_prompt_tokens"] for s in chosen)
    output = statistics.fmean(s["num_output_tokens"] for s in chosen)
    return Decimal(repr(prompt)), Decimal(repr(output))


def cost_profile(run: str, helm_ids: dict[str, str], review: str, label: str, prices: dict) -> dict:
    _name, _rev, key = MODELS[run]
    price = prices[key]
    prompt, output = token_means(run, helm_ids)
    inference = prompt * Decimal(repr(price["input_cost_per_token"])) + output * Decimal(
        repr(price["output_cost_per_token"])
    )
    zero = "0.00000000"
    return {
        "schema_version": "1.0.0",
        "profile_id": f"{MODELS[run][0].replace('.', '-')}-{label}",
        "currency": "USD",
        "horizon": "12 months",
        "forecast_volume": 100000,
        "variable_cost_mode": "observed_review",
        "baseline": {
            "fixed_cost": zero,
            "components": {"labeling": zero, "training": zero, "integration": zero},
            "inference_cost_per_request": q8(inference),
            "review_cost_per_item": review,
            "provenance": "analyst-supplied",
        },
        "specialist": {
            "fixed_cost": ENGINEERING_COST,
            "components": {
                "labeling": zero,
                "training": "100.00000000",
                "integration": "500.00000000",
            },
            "inference_cost_per_request": SPECIALIST_CPU_COST,
            "review_cost_per_item": review,
            "provenance": "analyst-supplied",
        },
        "quality_gate": {"min_macro_f1": "0.75000000", "min_per_class_recall": "0.50000000"},
        "sensitivity_review_costs": ["0.25000000", "1.00000000"],
    }


def build_all(out: Path) -> dict[str, bytes]:
    dataset, evaluation, extra = build_dataset()
    helm_ids = extra.pop("helm_ids")
    prices = json.loads((RAW / "litellm" / "model_prices_and_context_window.json").read_text())
    files: dict[str, dict] = {"dataset.json": dataset}
    for run, (name, _rev, _key) in MODELS.items():
        files[f"traces/{name}.json"] = build_trace(run, evaluation, helm_ids)
        for label, review in (("review-050", "0.50000000"), ("review-200", "2.00000000")):
            files[f"costs/{name}-{label}.json"] = cost_profile(run, helm_ids, review, label, prices)
    blobs = {
        rel: (json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode()
        for rel, doc in files.items()
    }
    lock = json.loads(LOCK.read_text())
    manifest = {
        "schema_version": "1.0.0",
        "task_id": BANKING_TASK_ID,
        "generator": "scripts/fetch_data.py",
        "sources": {rel: lock[rel] for rel in sorted(lock) if not rel.startswith("helm/")}
        | {rel: lock[rel] for rel in sorted(lock) if rel.startswith("helm/")},
        "default_general_model": MODELS[DEFAULT_MODEL][0],
        "evaluation_items": len(evaluation),
        "split_counts": {
            split: sum(1 for item in dataset["items"] if item["split"] == split)
            for split in ("train", "validation", "evaluation")
        },
        "train_rows_dropped_for_eval_overlap": extra["train_rows_dropped_for_eval_overlap"],
        "derived_files": {rel: sha256_bytes(blob) for rel, blob in sorted(blobs.items())},
    }
    blobs["manifest.json"] = (json.dumps(manifest, indent=1, sort_keys=True) + "\n").encode()
    for rel, blob in blobs.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob)
    return blobs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare a fresh build with the repo")
    parser.add_argument("--update-lock", action="store_true", help="re-pin raw SHA-256 values")
    args = parser.parse_args()
    ensure_raw(args.update_lock)
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            fresh = build_all(Path(tmp))
        stale = [
            rel
            for rel, blob in fresh.items()
            if not (OUT / rel).exists() or (OUT / rel).read_bytes() != blob
        ]
        if stale:
            print("derived files differ from a fresh build:", *stale, sep="\n  ")
            return 1
        print(f"OK: {len(fresh)} derived files match a fresh build from the pinned sources")
        return 0
    blobs = build_all(OUT)
    print(f"wrote {len(blobs)} files under {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
