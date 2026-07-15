PYTHON ?= .venv/Scripts/python.exe

.PHONY: setup seed test eval run lint check

setup:
	$(PYTHON) -m pip install -e "backend[dev]"
	cd frontend && npm install

seed:
	$(PYTHON) scripts/seed.py --reset

test:
	$(PYTHON) -m pytest backend/tests -q
	cd frontend && npm test -- --run

eval:
	$(PYTHON) scripts/run_eval.py --strategy bm25 --output artifacts/eval/baseline.json
	$(PYTHON) scripts/run_eval.py --strategy hybrid --output artifacts/eval/optimized.json --compare artifacts/eval/baseline.json

run:
	$(PYTHON) -m uvicorn app.main:app --app-dir backend --reload --port 8000

lint:
	$(PYTHON) -m ruff format --check backend scripts
	$(PYTHON) -m ruff check backend scripts
	$(PYTHON) -m mypy --config-file backend/pyproject.toml backend/app scripts

check: lint test eval
