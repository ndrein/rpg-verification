PYTHON ?= python3

.PHONY: test

test:
	$(PYTHON) ./tests/run_regression.py
