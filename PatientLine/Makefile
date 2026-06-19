# PatientLine — developer entrypoints. Synthetic data only.
.PHONY: help data eval test lint typecheck agent clean all ci

PY ?= python3

help:
	@echo "PatientLine targets:"
	@echo "  make data       Generate synthetic dataset (seed 42) into data/synthetic/"
	@echo "  make eval       Run the safety-first eval against the text-only brain"
	@echo "  make test       Run the pytest suite"
	@echo "  make lint       Ruff lint (if installed)"
	@echo "  make typecheck  mypy (if installed)"
	@echo "  make agent      Launch the local agent worker (needs LiveKit + keys)"
	@echo "  make ci         What CI runs: lint + typecheck + test + eval"
	@echo "  make clean      Remove caches and generated eval results"

data:
	$(PY) data/generate.py --seed 42

eval:
	$(PY) eval/run_eval.py

test:
	$(PY) -m pytest -q

lint:
	-ruff check .

typecheck:
	-mypy agent/patientline eval postcall integrations data || true

agent:
	cd agent && $(PY) -m patientline.session

ci: lint typecheck test eval

all: data test eval

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache eval/results
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
