# Changelog

## 0.2.0 - 2026-12-04

- Live demo (GitHub Pages): exact break-even calculator, quality with bootstrap intervals, per-label recall, drill-down over the 71 evaluation requests. Built from real data by CI.
- Real-data task `banking-intent-routing`: four Banking77 intents (CC BY 4.0), a specialist trained here, and recorded HELM answers of gpt-4o-mini, gpt-3.5-turbo and gpt-4o on the same rows, priced with LiteLLM token prices. `scripts/fetch_data.py` pins SHA-256 for every source and `--check` proves the committed files derive from them.
- `taskforge demo` now runs on the real task by default; the synthetic facilities fixtures remain for validator tests only.
- New `evidence` module: paired bootstrap CIs, exact McNemar test, calibration (ECE, Brier, ROC AUC, average precision), counterfactual replay with drawdown and shortfall quantile, PSI drift. Added to `report.json` and `report.md`.
- Per-task label dictionaries; trace confidence may be null; money allows 8 decimal places.
- Docs: foundation, data sources, validation with real metrics, architecture, model card, MLOps note, failure analysis. Build logs moved to `docs/history/`.
- Repo standards: CI with coverage, deploy and release workflows, Dependabot, templates, Code of Conduct, pre-commit, EditorConfig, generated third-party notices.


## 0.1.0

- Synthetic four-label facilities work orders, with template families kept inside one split.
- Recorded offline trace for `lexical-generalist` revision 1.0.0.
- CPU specialist (TF-IDF and logistic regression) retrained on each run. Coefficients are exported as JSON and are not loaded back.
- Macro-F1, per-class recall, and support counts that keep abstentions, timeouts, and no-results in the denominator.
- Decimal cost crossover. The modeled demo ties at 4,000 requests and first saves at 4,001 when the quality gate passes.
- `taskforge validate`, `taskforge analyze`, and `taskforge demo`.
