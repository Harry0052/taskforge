PY ?= .venv/bin/python
DEMO_PORT ?= 4173
export DEMO_PORT

.PHONY: install lint test build fetch-data check-data demo-data demo-build demo e2e screenshot notices

install:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r requirements-dev.txt
	.venv/bin/python -m pip install -e . --no-deps

lint:
	$(PY) -m ruff check src tests scripts
	$(PY) -m ruff format --check src tests scripts

test:
	$(PY) -m pytest -q --cov=taskforge --cov-report=term --cov-report=json:coverage.json

build:
	$(PY) -m pip wheel . --no-deps -w dist -q

fetch-data:
	$(PY) scripts/fetch_data.py

check-data:
	$(PY) scripts/fetch_data.py --check

demo-data:
	$(PY) scripts/build_demo_data.py

demo-build: demo-data
	cd demo && npm ci && npm run build

demo: demo-build
	cd demo && npm run preview

e2e: demo-build
	cd demo && npm run e2e -- --trace off

screenshot: demo-build
	cd demo && npm run screenshot

notices:
	$(PY) scripts/gen_notices.py
