"""Statistical evidence for one comparison: intervals, calibration, replay risk, drift.

Everything here reads the frozen evaluation rows that `analyze` already produced. It
trains nothing and calls no model, so it cannot leak evaluation labels into training.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import numpy as np
from scipy import stats
from sklearn.metrics import average_precision_score, roc_auc_score

SEED = 20261203
BOOTSTRAP_RESAMPLES = 10_000
REPLAY_PATHS = 500
CALIBRATION_BINS = 5


def _macro_f1_matrix(gold: np.ndarray, predicted: np.ndarray, n_labels: int) -> np.ndarray:
    """Macro-F1 for many resamples at once. `predicted` uses -1 for "no label".

    Rows with no label stay in the support (recall denominator) and never count as a
    predicted positive, the same rule `score.score_predictions` applies.
    """
    f1 = np.zeros(gold.shape[0])
    for label in range(n_labels):
        gold_is = gold == label
        pred_is = predicted == label
        tp = (gold_is & pred_is).sum(axis=1)
        denominator = gold_is.sum(axis=1) + pred_is.sum(axis=1)
        f1 += np.where(denominator > 0, 2 * tp / np.maximum(denominator, 1), 0.0)
    return f1 / n_labels


def encode(
    rows: list[dict[str, Any]], labels: list[str], key: str
) -> tuple[np.ndarray, np.ndarray]:
    index = {label: i for i, label in enumerate(labels)}
    gold = np.array([index[row["gold"]] for row in rows])
    predicted = np.array([index.get(row[key], -1) if row[key] is not None else -1 for row in rows])
    return gold, predicted


def macro_f1(gold: np.ndarray, predicted: np.ndarray, n_labels: int) -> float:
    return float(_macro_f1_matrix(gold[None, :], predicted[None, :], n_labels)[0])


def bootstrap_comparison(
    rows: list[dict[str, Any]], labels: list[str], *, resamples: int = BOOTSTRAP_RESAMPLES
) -> dict[str, Any]:
    """Percentile bootstrap CIs for macro-F1 and the paired difference, plus McNemar."""
    gold, specialist = encode(rows, labels, "specialist_label")
    _, general = encode(rows, labels, "general_label")
    n = len(rows)
    rng = np.random.default_rng(SEED)
    draw = rng.integers(0, n, size=(resamples, n))
    spec = _macro_f1_matrix(gold[draw], specialist[draw], len(labels))
    gen = _macro_f1_matrix(gold[draw], general[draw], len(labels))
    diff = spec - gen

    def interval(values: np.ndarray) -> list[float]:
        return [round(float(v), 4) for v in np.percentile(values, [2.5, 97.5])]

    spec_ok = specialist == gold
    gen_ok = general == gold
    only_specialist = int((spec_ok & ~gen_ok).sum())
    only_general = int((~spec_ok & gen_ok).sum())
    discordant = only_specialist + only_general
    p_value = float(stats.binomtest(only_specialist, discordant, 0.5).pvalue) if discordant else 1.0
    point_spec = macro_f1(gold, specialist, len(labels))
    point_gen = macro_f1(gold, general, len(labels))
    return {
        "method": "percentile bootstrap over evaluation items, paired resampling",
        "seed": SEED,
        "resamples": resamples,
        "items": n,
        "specialist_macro_f1": {"point": round(point_spec, 4), "ci95": interval(spec)},
        "general_macro_f1": {"point": round(point_gen, 4), "ci95": interval(gen)},
        "macro_f1_difference": {
            "point": round(point_spec - point_gen, 4),
            "ci95": interval(diff),
            "effect_size": "specialist minus general, in macro-F1 points (0 to 1 scale)",
        },
        "mcnemar_exact": {
            "only_specialist_correct": only_specialist,
            "only_general_correct": only_general,
            "p_value_two_sided": round(p_value, 6),
        },
        "assumptions": [
            "Evaluation items are treated as independent draws from one population.",
            "The general model was run once (temperature 0), so run-to-run variance is not measured.",
            "Intervals describe sampling error on this evaluation set only; they say nothing "
            "about label noise or a shifted request mix.",
        ],
    }


def calibration(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Reliability of the specialist's top-class probability, and its ranking power.

    `specialist_confidence` is the probability of the predicted class. The score asks how
    well that number separates correct from incorrect predictions.
    """
    scored = [r for r in rows if r["specialist_label"] is not None]
    confidence = np.array([float(r["specialist_confidence"]) for r in scored])
    correct = np.array([r["specialist_label"] == r["gold"] for r in scored], dtype=float)
    edges = np.linspace(0.0, 1.0, CALIBRATION_BINS + 1)
    bins = []
    ece = 0.0
    for low, high in zip(edges[:-1], edges[1:], strict=True):
        mask = (confidence >= low) & ((confidence < high) | (high == 1.0))
        if not mask.any():
            continue
        weight = mask.sum() / len(scored)
        gap = abs(confidence[mask].mean() - correct[mask].mean())
        ece += weight * gap
        bins.append(
            {
                "range": [round(float(low), 2), round(float(high), 2)],
                "count": int(mask.sum()),
                "mean_confidence": round(float(confidence[mask].mean()), 4),
                "accuracy": round(float(correct[mask].mean()), 4),
            }
        )
    both_classes = 0 < correct.sum() < len(correct)
    return {
        "scored_items": len(scored),
        "expected_calibration_error": round(float(ece), 4),
        "brier_score": round(float(np.mean((confidence - correct) ** 2)), 4),
        "correctness_roc_auc": round(float(roc_auc_score(correct, confidence)), 4)
        if both_classes
        else None,
        "correctness_average_precision": round(
            float(average_precision_score(correct, confidence)), 4
        )
        if both_classes
        else None,
        "bins": bins,
        "note": "Top-class probability of the TF-IDF logistic regression versus whether "
        "that prediction was right. Small bins are noisy at this sample size.",
    }


def _item_costs(party: dict[str, Any], mode: str, not_scored: np.ndarray) -> np.ndarray:
    if mode == "modeled":
        return np.full(len(not_scored), float(Decimal(party["modeled_variable_cost_per_request"])))
    inference = float(Decimal(party["inference_cost_per_request"]))
    review = float(Decimal(party["review_cost_per_item"]))
    return inference + review * not_scored.astype(float)


def counterfactual_replay(
    rows: list[dict[str, Any]],
    costs: dict[str, Any],
    *,
    paths: int = REPLAY_PATHS,
    requests: int | None = None,
) -> dict[str, Any]:
    """Replay recorded outcomes in seeded random orders and track the net position.

    This is a bootstrap of real per-request outcomes, not a time series: Banking77 has
    no timestamps, so ordering is resampled and the figures describe sampling risk only.
    Net position = cumulative saving minus the specialist's extra fixed cost. The
    probability, quantile and drawdown use floats; the headline crossover stays Decimal.
    """
    mode = costs["variable_cost_mode"]
    specialist_missed = np.array([r["specialist_status"] != "scored" for r in rows])
    general_missed = np.array([r["general_status"] != "scored" for r in rows])
    saving = _item_costs(costs["baseline"], mode, general_missed) - _item_costs(
        costs["specialist"], mode, specialist_missed
    )
    fixed = float(
        Decimal(costs["specialist"]["fixed_cost"]) - Decimal(costs["baseline"]["fixed_cost"])
    )
    requests = requests or int(costs["forecast_volume"])
    rng = np.random.default_rng(SEED + 1)
    final = np.empty(paths)
    drawdown = np.empty(paths)
    for path in range(paths):
        net = -fixed + np.cumsum(saving[rng.integers(0, len(rows), size=requests)])
        peak = np.maximum.accumulate(np.maximum(net, -fixed))
        final[path] = net[-1]
        drawdown[path] = (peak - net).max()
    return {
        "method": "seeded bootstrap replay of recorded per-item outcomes (not a time series)",
        "seed": SEED + 1,
        "paths": paths,
        "requests_per_path": requests,
        "mean_saving_per_request": round(float(saving.mean()), 8),
        "fixed_cost_gap": round(fixed, 8),
        "probability_net_positive_at_end": round(float((final > 0).mean()), 4),
        "net_position_p05": round(float(np.percentile(final, 5)), 4),
        "net_position_median": round(float(np.median(final)), 4),
        "max_drawdown_p95": round(float(np.percentile(drawdown, 95)), 6),
        "var_style_note": "net_position_p05 is the 5th percentile of the net position after "
        "the stated number of requests, a one-sided 95 percent shortfall level.",
    }


def population_stability_index(
    reference: list[str], current: list[str], labels: list[str]
) -> float:
    """PSI of predicted-label shares, with a small floor so empty cells stay finite."""
    floor = 1e-4
    total = 0.0
    for label in labels:
        p = max(reference.count(label) / max(len(reference), 1), floor)
        q = max(current.count(label) / max(len(current), 1), floor)
        total += (q - p) * float(np.log(q / p))
    return round(total, 4)


def drift_snapshot(
    validation_labels: list[str], evaluation_predictions: list[str], labels: list[str]
) -> dict[str, Any]:
    psi = population_stability_index(validation_labels, evaluation_predictions, labels)
    return {
        "metric": "PSI of label shares: validation gold labels versus evaluation predictions",
        "psi": psi,
        "reading": "rule of thumb, not a test: below 0.10 stable, 0.10 to 0.25 watch, "
        "above 0.25 investigate",
    }


def compute_evidence(
    result_items: list[dict[str, Any]],
    labels: list[str],
    costs: dict[str, Any],
    validation_labels: list[str],
) -> dict[str, Any]:
    predicted = [r["specialist_label"] for r in result_items if r["specialist_label"] is not None]
    return {
        "comparison": bootstrap_comparison(result_items, labels),
        "calibration": calibration(result_items),
        "replay": counterfactual_replay(result_items, costs),
        "drift": drift_snapshot(validation_labels, predicted, labels),
    }
