# Model card: banking-intent specialist

- **Model:** TF-IDF (word 1-2 grams, `[a-z0-9]+` tokens) + `LogisticRegression(C=1.0, lbfgs, max_iter=500, seed 0)`, scikit-learn 1.9.1. Retrained on every run (about 0.1 s on one CPU thread). No weights are shipped or loaded.
- **Task:** route one customer message to one of `cancel_transfer`, `contactless_not_working`, `get_physical_card`, `pending_top_up`.
- **Training data:** 350 Banking77 train rows (CC BY 4.0); 97 validation rows choose the abstention cutoff (the validation optimum was 0.0, so it never abstains). Text families are never split across train, validation and evaluation.
- **Evaluation:** 71 held-out Banking77 test rows. Macro-F1 0.9066 (95% CI 0.828 to 0.970); recall 0.647 to 1.000 per class. See `docs/validation.md`.
- **Intended use:** to decide whether a narrow recurring text task justifies a specialist. Not for production routing; no hosted API, autonomous routing, or decisions about people.
- **Known limits:** four labels only; English banking queries; noisy labels (the specialist learns dataset convention); probabilities are under-confident; n = 71.
- **Monitoring note:** see `docs/mlops.md`.
