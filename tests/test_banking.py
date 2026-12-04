"""Real-data task: Banking77 text, recorded HELM outputs, LiteLLM prices."""

from __future__ import annotations

import copy
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from taskforge import evidence
from taskforge.analyze import analyze_documents, analyze_paths
from taskforge.errors import TaskForgeError
from taskforge.score import score_predictions
from taskforge.train import train_specialist
from taskforge.validate import (
    BANKING_LABELS,
    load_json_object,
    validate_costs,
    validate_dataset,
    validate_trace,
)

DATA = Path(__file__).resolve().parents[1] / "src" / "taskforge" / "data"
BANK = DATA / "banking"
MODELS = ("gpt-4o-mini", "gpt-3.5-turbo", "gpt-4o")


@pytest.fixture(scope="module")
def result() -> dict:
    return analyze_paths(
        BANK / "dataset.json",
        BANK / "traces" / "gpt-4o-mini.json",
        BANK / "costs" / "gpt-4o-mini-review-050.json",
    )


def test_manifest_hashes_match_the_committed_derived_files() -> None:
    manifest = json.loads((BANK / "manifest.json").read_text())
    assert manifest["derived_files"]
    for rel, digest in manifest["derived_files"].items():
        assert hashlib.sha256((BANK / rel).read_bytes()).hexdigest() == digest, rel


def test_every_model_validates_and_keeps_all_rows_in_the_denominator() -> None:
    dataset = validate_dataset(load_json_object(BANK / "dataset.json"))
    evaluation = [i for i in dataset["items"] if i["split"] == "evaluation"]
    assert dataset["label_set"] == list(BANKING_LABELS)
    for model in MODELS:
        trace = validate_trace(load_json_object(BANK / "traces" / f"{model}.json"), dataset)
        assert len(trace["results"]) == len(evaluation) == 71
        for profile in ("review-050", "review-200"):
            validate_costs(load_json_object(BANK / "costs" / f"{model}-{profile}.json"))


def test_no_text_family_crosses_a_split() -> None:
    dataset = load_json_object(BANK / "dataset.json")
    seen: dict[str, str] = {}
    for item in dataset["items"]:
        assert seen.setdefault(item["template_family"], item["split"]) == item["split"]
    texts = {i["text"].lower() for i in dataset["items"] if i["split"] == "evaluation"}
    assert not texts & {i["text"].lower() for i in dataset["items"] if i["split"] != "evaluation"}


def test_per_label_support_matches_the_gold_labels(result: dict) -> None:
    support = {
        row["label"]: row["support"] for row in result["models"]["general"]["metrics"]["per_label"]
    }
    gold: dict[str, int] = {}
    for item in result["items"]:
        gold[item["gold"]] = gold.get(item["gold"], 0) + 1
    assert support == gold
    assert sum(support.values()) == 71


def test_facilities_trace_is_rejected_against_the_banking_dataset() -> None:
    dataset = validate_dataset(load_json_object(BANK / "dataset.json"))
    with pytest.raises(TaskForgeError) as caught:
        validate_trace(load_json_object(DATA / "general_trace.json"), dataset)
    assert caught.value.code == "unsupported_task"


def test_a_scored_label_outside_the_banking_dictionary_is_rejected() -> None:
    dataset = validate_dataset(load_json_object(BANK / "dataset.json"))
    trace = load_json_object(BANK / "traces" / "gpt-4o-mini.json")
    row = next(r for r in trace["results"] if r["scoring_status"] == "scored")
    row["output_label"] = "hvac"
    with pytest.raises(TaskForgeError) as caught:
        validate_trace(trace, dataset)
    assert caught.value.code == "label_dictionary_mismatch"


def test_golden_cases_reproduce(result: dict) -> None:
    golden = json.loads((Path(__file__).parent / "golden" / "banking_golden.json").read_text())
    by_id = {item["item_id"]: item for item in result["items"]}
    assert len(golden["cases"]) >= 12
    for case in golden["cases"]:
        got = by_id[case["item_id"]]
        for key in ("text", "gold", "specialist_label", "general_label", "general_status"):
            assert got[key] == case[key], (case["item_id"], key)


def test_the_headline_numbers_for_the_default_profile(result: dict) -> None:
    assert result["quality_gate"]["passed"] is True
    assert result["costs"]["crossover"]["first_strict_saving_request"] == 3548
    assert Decimal(result["quality_gate"]["specialist_macro_f1"]) > Decimal("0.9")


def test_frozen_quality_does_not_move_with_review_price() -> None:
    dataset = validate_dataset(load_json_object(BANK / "dataset.json"))
    trace = validate_trace(load_json_object(BANK / "traces" / "gpt-4o-mini.json"), dataset)
    cheap = validate_costs(load_json_object(BANK / "costs" / "gpt-4o-mini-review-050.json"))
    dear = validate_costs(load_json_object(BANK / "costs" / "gpt-4o-mini-review-200.json"))
    a = analyze_documents(dataset, trace, cheap)
    b = analyze_documents(dataset, trace, dear)
    assert a["quality_gate"]["specialist_macro_f1"] == b["quality_gate"]["specialist_macro_f1"]
    first = a["costs"]["crossover"]["first_strict_saving_request"]
    assert first != b["costs"]["crossover"]["first_strict_saving_request"]


def test_bootstrap_macro_f1_matches_the_decimal_scorer(result: dict) -> None:
    labels = list(BANKING_LABELS)
    gold, specialist = evidence.encode(result["items"], labels, "specialist_label")
    expected = Decimal(result["quality_gate"]["specialist_macro_f1"])
    assert abs(Decimal(evidence.macro_f1(gold, specialist, 4)) - expected) < Decimal("1e-6")
    rows = [
        {
            "gold": i["gold"],
            "predicted_label": i["general_label"],
            "scoring_status": i["general_status"],
        }
        for i in result["items"]
    ]
    general = Decimal(score_predictions(rows, labels)["macro_f1_exact"])
    _, general_pred = evidence.encode(result["items"], labels, "general_label")
    assert abs(Decimal(evidence.macro_f1(gold, general_pred, 4)) - general) < Decimal("1e-9")


def test_evidence_is_deterministic_and_internally_consistent(result: dict) -> None:
    again = analyze_paths(
        BANK / "dataset.json",
        BANK / "traces" / "gpt-4o-mini.json",
        BANK / "costs" / "gpt-4o-mini-review-050.json",
    )
    assert again["evidence"] == result["evidence"]
    cmp = result["evidence"]["comparison"]
    low, high = cmp["macro_f1_difference"]["ci95"]
    assert low < cmp["macro_f1_difference"]["point"] < high
    mc = cmp["mcnemar_exact"]
    assert (mc["only_specialist_correct"], mc["only_general_correct"]) == (23, 4)
    cal = result["evidence"]["calibration"]
    assert sum(b["count"] for b in cal["bins"]) == cal["scored_items"]


def test_replay_of_constant_savings_has_no_drawdown() -> None:
    row = {"specialist_status": "scored", "general_status": "scored"}
    party = {"fixed_cost": "10", "inference_cost_per_request": "1", "review_cost_per_item": "0"}
    costs = {
        "variable_cost_mode": "observed_review",
        "forecast_volume": 100,
        "baseline": {**party, "fixed_cost": "0", "inference_cost_per_request": "3"},
        "specialist": party,
    }
    out = evidence.counterfactual_replay([row, row], costs, paths=5, requests=100)
    assert out["net_position_median"] == 190.0  # 100 requests x saving 2, minus fixed 10
    assert out["max_drawdown_p95"] == 0.0
    assert out["probability_net_positive_at_end"] == 1.0


def test_psi_is_zero_for_identical_shares() -> None:
    labels = ["a", "b"]
    assert evidence.population_stability_index(["a", "b"], ["b", "a"], labels) == 0.0
    assert evidence.population_stability_index(["a", "a"], ["b", "b"], labels) > 0.25


def test_evaluation_labels_cannot_reach_training() -> None:
    """No look-ahead: the frozen model and cutoff depend only on train and validation."""
    dataset = validate_dataset(load_json_object(BANK / "dataset.json"))
    train = [i for i in dataset["items"] if i["split"] == "train"]
    validation = [i for i in dataset["items"] if i["split"] == "validation"]
    before = train_specialist(train, validation, dataset["label_set"])
    shuffled = copy.deepcopy(dataset)
    rng = np.random.default_rng(1)
    evaluation = [i for i in shuffled["items"] if i["split"] == "evaluation"]
    new_labels = rng.permutation([i["label"] for i in evaluation])
    for item, label in zip(evaluation, new_labels, strict=True):
        item["label"] = str(label)
    train2 = [i for i in shuffled["items"] if i["split"] == "train"]
    validation2 = [i for i in shuffled["items"] if i["split"] == "validation"]
    after = train_specialist(train2, validation2, shuffled["label_set"])
    assert after["threshold"] == before["threshold"]
    assert after["export"]["coef"] == before["export"]["coef"]
