# Architecture

```mermaid
flowchart LR
  subgraph Sources[Pinned open sources]
    B77[Banking77 CSV, CC BY 4.0]
    HELM[HELM recorded outputs]
    LL[LiteLLM prices]
  end
  Sources -->|scripts/fetch_data.py, SHA-256 verified| FILES[src/taskforge/data/banking dataset + traces + cost profiles]
  FILES --> V[validate.py: schemas, leakage, label dictionary]
  V --> T[train.py: TF-IDF + logistic regression, cutoff frozen on validation]
  V --> G[general trace import: no model call, no pickle]
  T --> S[score.py: macro-F1, recall, denominators]
  G --> S
  S --> C[cost.py: Decimal crossover]
  S --> E[evidence.py: bootstrap, McNemar, calibration, replay, PSI]
  C --> R[report.py: report.json + report.md]
  E --> R
  R --> D[scripts/build_demo_data.py -> demo/public/data/results.json]
  D --> W[demo/: Vite + TypeScript, BigInt break-even calculator]
  W --> P[GitHub Pages via gh-pages]
```

Modules keep the stages separate: `validate` (inputs and trust boundary), `train`, `generalist` (the 0.1.0 synthetic lexical trace recorder, tests only), `score`, `cost`, `evidence`, `analyze` (orchestration), `report`, `cli`.

Trust boundary: inputs are JSON objects only, size-capped; money is a decimal string with at most 8 places; no `pickle`/`joblib.load` is ever called; the specialist is retrained from the dataset on each run and `specialist-export.json` is inspection output.

Each task (`facilities-work-order-routing`, `banking-intent-routing`) has exactly one four-label dictionary in `validate.TASKS`; a trace or dataset that mixes dictionaries is rejected.

The demo does not re-implement the engine. Python computes all quality figures and crossovers at build time; TypeScript only recomputes the cheap integer cost arithmetic live, and the e2e test compares it with Python's values.
