.PHONY: help data eval pan test demo lint clean venv all ci

PY ?= python3
VENV := .venv
VPY := $(VENV)/bin/python

help:
	@echo "WillCall — make targets:"
	@echo "  make venv    - create .venv and install dev deps (pytest, PyYAML, ruff)"
	@echo "  make data    - generate synthetic data (seed 42)"
	@echo "  make eval    - run the safety eval (scenarios + PAN scan; release gate)"
	@echo "  make pan     - run the standalone PAN scan"
	@echo "  make test    - run the pytest suite"
	@echo "  make demo    - run the offline scripted demo"
	@echo "  make lint    - ruff check (if installed)"
	@echo "  make ci      - data + test + eval (what CI runs)"
	@echo "  make clean   - remove caches and eval output"

venv:
	$(PY) -m venv $(VENV)
	$(VPY) -m pip install --quiet --upgrade pip pytest PyYAML ruff

data:
	$(PY) data/generate.py --seed 42

eval: data
	$(PY) eval/run_eval.py

pan:
	$(PY) eval/pan_scan.py

test:
	$(PY) -m pytest agent/tests -q

demo: data
	cd agent && $(PY) -m willcall.demo

lint:
	-ruff check agent payment postcall data eval

ci: data test eval

all: venv ci

clean:
	rm -rf eval/out runtime
	find . -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name '.pytest_cache' -prune -exec rm -rf {} + 2>/dev/null || true
