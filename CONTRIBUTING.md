# Contributing

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install -e . --no-deps
pytest
ruff check src tests scripts
ruff format --check src tests scripts
taskforge demo --output reports/demo
```

## Scope

Changes should keep four labels per task, one CPU specialist, and recorded general-model traces. Hosted APIs, general-model training, and decisions about workers or facilities staff stay out.

## Fixtures and data

Files under `src/taskforge/data/banking/` and `demo/public/data/` are generated: change `scripts/fetch_data.py` or `scripts/build_demo_data.py` and rerun them, never edit by hand. New sources need a license, a pinned SHA-256 in `data/sources.lock.json` and an entry in `docs/data-sources.md`. The synthetic files directly under `src/taskforge/data/` are validator test inputs only.

## Reports

Money stays decimal strings. Quality and cost stay in separate sections of the report. A failed quality gate still prints the arithmetic and does not mark the specialist eligible.

## Secrets

Do not commit credentials, access tokens, or private traces.
