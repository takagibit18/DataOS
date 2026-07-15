PYTHON ?= .venv/Scripts/python.exe

.PHONY: setup seed test eval run lint check verify

setup:
	$(PYTHON) -m pip install -e "backend[dev]"
	npm --prefix frontend ci

seed:
	$(PYTHON) scripts/seed.py --reset

test:
	$(PYTHON) -m pytest backend/tests -q
	cd frontend && npm test -- --run

eval:
	$(PYTHON) scripts/run_eval.py --strategy bm25 --output artifacts/eval/baseline.json
	$(PYTHON) scripts/run_eval.py --strategy hybrid --output artifacts/eval/optimized.json --compare artifacts/eval/baseline.json --report artifacts/eval/comparison.md

run:
	$(PYTHON) scripts/run_local.py

lint:
	$(PYTHON) -m ruff format --check backend scripts
	$(PYTHON) -m ruff check backend scripts
	$(PYTHON) -m mypy --config-file backend/pyproject.toml backend/app scripts
	npm --prefix frontend run lint
	npm --prefix frontend run typecheck

check:
	$(PYTHON) scripts/check.py

verify:
	$(PYTHON) scripts/verify.py
