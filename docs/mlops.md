# MLOps and drift note

What to watch if the specialist ever served real traffic (it does not today):

1. **Label-share drift.** `evidence.drift_snapshot` computes the PSI between validation gold labels and predicted labels. 0.137 on the shipped evaluation set. Rule of thumb: below 0.10 stable, 0.10 to 0.25 watch, above 0.25 investigate. It is not a hypothesis test.
2. **Calibration.** The top-class probability is under-confident (ECE 0.23). Recalibrate on a larger validation set before using it to gate automation.
3. **Reproducibility.** Sources are SHA-256 pinned; `python scripts/fetch_data.py --check` proves the committed task files derive from them; training is seeded and CPU-only, so the same pins reproduce the same coefficients.
4. **Retrain trigger.** Re-run the gate (macro-F1 at least 0.75, every recall at least 0.50) on a fresh locked sample after any change of request mix. A failed gate makes the specialist ineligible regardless of cost.
5. **Price drift.** Re-pin the LiteLLM commit and rerun `fetch_data.py --update-lock`; crossover volumes move with the review price far more than with token prices.
