PYTHON ?= python3

.PHONY: test test-basic test-extended test-expr gen

test:
	$(PYTHON) ./tests/run_regression.py --suite all

test-basic:
	$(PYTHON) ./tests/run_regression.py --suite basic

test-extended:
	$(PYTHON) ./tests/run_regression.py --suite extended

test-expr:
	$(PYTHON) ./tests/run_regression.py --suite expr

gen:
	$(PYTHON) ./generate_programs_and_verify.py
