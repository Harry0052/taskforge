# Data sources

All raw files are fetched by `python scripts/fetch_data.py`, which tries the canonical URL, verifies the SHA-256 in `data/sources.lock.json` and rebuilds `src/taskforge/data/banking/`. `--check` rebuilds in a temp directory and fails if any committed derived file differs. Raw downloads (`data/raw/`) are git-ignored. No account or key is needed.

| Source | License | URL | SHA-256 (first 16) | Used for |
| --- | --- | --- | --- | --- |
| Banking77 `train.csv` (10,003 rows) | CC BY 4.0 | `raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/57ec275d.../banking_data/train.csv` | b06e26ac675513959a63135f | Specialist training and validation |
| Banking77 `test.csv` (3,080 rows) | CC BY 4.0 | same path, `test.csv` | d12d6e3bc4c3103966ae786d | Locked evaluation text |
| HELM `banking77:model=<run>/display_predictions.json`, `instances.json`, `run_spec.json` for gpt-4o-mini-2024-07-18, gpt-3.5-turbo-0125, gpt-4o-2024-05-13 | HELM project code is Apache-2.0; the license of the published run outputs is not separately stated (not verified) | `storage.googleapis.com/crfm-helm-public/finance/benchmark_output/runs/v1.0.0/` | per file in `data/sources.lock.json` | Recorded general-model answers, token counts, latency |
| LiteLLM `model_prices_and_context_window.json` at commit d81f646 | MIT (outside `litellm/enterprise/`) | `raw.githubusercontent.com/BerriAI/litellm/d81f6469.../` | in `data/sources.lock.json` | USD per input/output token |

Attribution: Banking77 is by Casanueva et al. (2020), PolyAI, CC BY 4.0. Changes made here: restricted to four intents, split, and re-identified; text is unchanged. The canonical hosts are the publishers' own; the Hugging Face copy of Banking77 is not reachable from the build environment and is not used.

## How the four-label task is built

- Labels: `cancel_transfer`, `contactless_not_working`, `get_physical_card`, `pending_top_up` (chosen for high support among the HELM sample; fixed before looking at any model result).
- Evaluation items: the 71 rows of the HELM 1,000-row Banking77 test sample whose gold label is one of the four. Each is checked against `test.csv` (text and label must match the HELM instance).
- Training/validation: 447 of the four labels' `train.csv` rows; a group of identical normalised texts ("family") goes wholly to train (350) or validation (97). Rows whose family appears in evaluation would be dropped; 0 were.
- General-model trace: each HELM answer is mapped to the four-label dictionary. An answer outside it (the model chose another of the 77 intents, or an invalid string) is recorded as `abstain` with no label, because it cannot route the request. It stays in every denominator. Rows are never dropped. The HELM prompt listed all 77 intents, so the general model faced a harder task than a four-way prompt would be; this is a stated limit of the comparison.
- Latency is the HELM `inference_runtime` of the hosted call. Hardware is not disclosed.

## What is analyst-supplied (not data)

| Assumption | Value | Where |
| --- | --- | --- |
| Review price per request that gets no automatic label | 0.50 USD (default), 0.25, 1.00, 2.00 | `costs/*.json`, calculator slider |
| Specialist build cost | 600 USD (8 h at 75 USD; training 100, integration 500, labeling 0 because labels already exist) | `costs/*.json` |
| Specialist CPU cost per request | 0.0000005 USD | `costs/*.json` |
| Forecast volume and horizon | 100,000 requests, 12 months | `costs/*.json` |

The general model's inference cost per request is not an assumption: it is recorded mean prompt and output tokens over the 71 rows times the LiteLLM prices.

## Synthetic fixtures

`src/taskforge/data/dataset.json`, `general_trace.json`, `costs/` and `invalid/` are original synthetic facilities work orders from 0.1.0. They exist only to test the validators and edge cases. They are not shown in the demo, the README results or any claim.
