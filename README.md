# TaskForge

[![Live demo](https://img.shields.io/badge/live%20demo-open-1f5fd1)](https://harry0052.github.io/taskforge/)
[![CI](https://github.com/Harry0052/taskforge/actions/workflows/ci.yml/badge.svg)](https://github.com/Harry0052/taskforge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Release](https://img.shields.io/github/v/release/Harry0052/taskforge)](https://github.com/Harry0052/taskforge/releases)
[![Coverage](https://img.shields.io/endpoint?url=https://harry0052.github.io/taskforge/badges/coverage.json)](https://github.com/Harry0052/taskforge/actions/workflows/deploy-demo.yml)

**Live demo: <https://harry0052.github.io/taskforge/>**

TaskForge tells a machine-learning engineer whether a small CPU classifier beats a general model on one narrow text task, and at which request volume the specialist's total cost becomes strictly lower.

![TaskForge live demo](docs/assets/demo.png)

## What it shows (real data)

Four Banking77 intents (`cancel_transfer`, `contactless_not_working`, `get_physical_card`, `pending_top_up`). A TF-IDF logistic regression is trained here. It is compared on the same 71 held-out requests with the real recorded answers of gpt-4o-mini, gpt-3.5-turbo and gpt-4o from the public Stanford HELM run, priced with real LiteLLM token prices. No model is called and no API key is needed.

For the default profile (gpt-4o-mini, review price 0.50 USD, build cost 600 USD):

- Specialist macro-F1 **0.907** (95% CI 0.828 to 0.970) against **0.704** for the general model; gate (macro-F1 at least 0.75 and every recall at least 0.50) passed.
- First strict saving at request **3,548**. It moves to 7,092 at a 0.25 review price and 1,775 at 1.00. Quality does not change when the price does.
- Read `docs/validation.md` before trusting this: n = 71, noisy Banking77 labels drive much of the gap, and the review price dominates the dollars.

Measured timings are reported separately from cost assumptions and are never converted to money.

## Quickstart

```bash
make install        # venv + pinned dependencies
make demo           # builds the demo data and site, serves it at http://127.0.0.1:4173
```

CLI only:

```bash
taskforge demo --output reports/demo     # real Banking77 task, recorded gpt-4o-mini trace
```

Stdout is a JSON summary; the human report is `reports/demo/report.md` (same figures in `report.json`).

## Architecture

```mermaid
flowchart LR
  SRC[Banking77 + HELM outputs + LiteLLM prices] -->|fetch_data.py, SHA-256| FILES[committed task files]
  FILES --> V[validate] --> T[train specialist] --> S[score] --> C[cost crossover]
  V --> G[import recorded trace] --> S
  S --> E[evidence: CIs, calibration, replay, PSI]
  C --> R[report.json / report.md]
  E --> R --> D[demo data JSON] --> W[static demo: TypeScript calculator]
```

More in `docs/ARCHITECTURE.md`.

## Features

- Validation that rejects leaked text families, repeated ids, missing general-model rows and mixed label dictionaries.
- Macro-F1 and per-label recall with abstentions, timeouts and no-results kept in the denominator.
- Exact `Decimal` crossover, including the first strict saving one request after a tie.
- Bootstrap intervals, exact McNemar test, calibration, counterfactual replay with drawdown, PSI drift.
- Safe by construction: no pickle loading; the specialist is retrained from data.

## Usage

```bash
taskforge validate --dataset D.json --trace T.json --costs C.json
taskforge analyze  --dataset D.json --trace T.json --costs C.json --output out/
```

The shipped real task is in `src/taskforge/data/banking/` (`dataset.json`, `traces/<model>.json`, `costs/<model>-review-050.json`). A bad file exits 2 with a code and a fix.

## Data

Sources, licenses, SHA-256 pins and the analyst-supplied assumptions are in `docs/data-sources.md`. `make fetch-data` re-downloads and verifies; `make check-data` proves the committed files derive from the pinned sources. The 0.1.0 synthetic facilities files remain only as validator test inputs.

## Tests

```bash
make lint
make test      # 49 tests, 87% line coverage at 0.2.0
make e2e       # Playwright against the built site
```

## Tech stack

Python 3.11+, NumPy, SciPy, scikit-learn, pytest, ruff; TypeScript, Vite, Chart.js, Playwright for the demo. All open source; licenses in `THIRD_PARTY_NOTICES.md`.

## Roadmap

- More intents (a larger evaluation sample narrows the intervals).
- A four-way prompt trace recorded with a local model such as Ollama.
- An error-cost term for scored but misrouted requests.

## Contributing

See `CONTRIBUTING.md` and `CODE_OF_CONDUCT.md`. Report vulnerabilities as in `SECURITY.md`. History: `CHANGELOG.md`.

## License

MIT, see `LICENSE`. Banking77 is CC BY 4.0 (PolyAI). Research software, not advice.
