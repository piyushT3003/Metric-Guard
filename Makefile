PYTHON ?= python
.PHONY: setup test benchmark web-build dev lint
setup test benchmark web-build dev lint:
	$(PYTHON) scripts/tasks.py $@

