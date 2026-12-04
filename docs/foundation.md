# Foundation research

Checked on 2026-12-04 with `gh api search/repositories` (stars, last push, license as GitHub reports them). Stars are a popularity signal only.

| Candidate | Stars | Last push | License | Decision |
| --- | ---: | --- | --- | --- |
| scikit-learn/scikit-learn | 68,458 | 2026-12-03 | BSD-3-Clause | **Used.** TF-IDF, logistic regression, ROC/AP metrics. CPU-only, deterministic with a seed, no weights to download. |
| BerriAI/litellm | 64,439 | 2026-12-04 | MIT outside `litellm/enterprise/` (GitHub reports NOASSERTION because of that carve-out) | **Data only.** Its `model_prices_and_context_window.json`, pinned to commit `d81f646`, gives real per-token prices. The library is not a dependency: TaskForge calls no hosted model. |
| stanford-crfm/helm | 2,985 | 2026-09-01 | Apache-2.0 | **Data only.** Public run outputs (`crfm-helm-public`, finance v1.0.0, `banking77`) give real recorded general-model answers, token counts and latencies for the same Banking77 test rows. The harness is not run here. |
| PolyAI-LDN/task-specific-datasets | 175 | 2022-04-29 | CC-BY-4.0 | **Data.** Banking77 train/test CSV, the canonical publisher copy. |
| EleutherAI/lm-evaluation-harness | 14,581 | 2026-11-04 | MIT | Rejected as a dependency. It runs models; we replay recorded outputs. Its idea (frozen tasks, golden cases) is reflected in `tests/golden/`. |
| huggingface/transformers | 169,589 | 2026-12-04 | Apache-2.0 | Rejected. A fine-tuned transformer needs weights and more compute than the "CPU-friendly specialist" boundary allows, and Hugging Face hosts are not reachable from the build sandbox. |
| ollama/ollama | 189,018 | 2026-12-04 | MIT | Rejected for the demo. A local run would need model downloads; the recorded HELM answers keep the demo offline. A reasonable way to record a new trace later. |
| mlflow/mlflow | 29,072 | 2026-12-03 | Apache-2.0 | Rejected. Experiment tracking is out of scope for one estimator; `docs/model-card.md` and the hashed manifest cover provenance. |

Why this shape: the research question is a comparison on identical items. Banking77 supplies real text with labels, HELM supplies what real general models answered for those same rows, LiteLLM supplies what they cost. Only the specialist is trained here.
