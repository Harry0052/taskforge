# CLAUDE.md

Python 3.11+ (tested 3.12). Demo in `demo/` (Vite + TypeScript, Node 22).

## Commands

- Install: `make install` (venv, `requirements-dev.txt`, `pip install -e . --no-deps`)
- Lint: `make lint` (ruff check + format --check on src tests scripts)
- Test with coverage: `make test`
- Build wheel: `make build`
- Fetch/verify data: `make fetch-data` (downloads to `data/raw/`, SHA-256 checked, rebuilds `src/taskforge/data/banking/`); `make check-data` compares a fresh build to the repo
- Demo data + site: `make demo-build` (runs `scripts/build_demo_data.py`, then `npm ci && npm run build` in `demo/`; output `demo/dist`)
- Serve demo: `make demo` (set `DEMO_PORT`, default 4173)
- E2E: `make e2e` (Playwright 1.63.0; `BASE_URL=... npm run e2e` in `demo/` targets a live site)
- Screenshot for README: `make screenshot` -> `docs/assets/demo.png`
- CLI: `taskforge demo|analyze|validate`; notices: `make notices`

## Conventions

- Real data only in the demo and README. Fixtures must be derived from real data with a recorded source and SHA-256. The 0.1.0 synthetic files under `src/taskforge/data/` (not `banking/`) are validator test inputs only.
- Never edit `src/taskforge/data/banking/` or `demo/public/data/` by hand; regenerate with the scripts.
- Money is a `Decimal` string, at most 8 places. No `pickle`/`joblib.load` of imported artifacts.
- Unrouted rows (abstain, timeout, no_result) stay in every denominator.
- Each task has one four-label dictionary in `validate.TASKS`.
- Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `ci:`, `build:`, `chore:`). No secrets; run `gitleaks detect --no-banner`.
- Pin GitHub Actions to full commit SHAs with a version comment.
