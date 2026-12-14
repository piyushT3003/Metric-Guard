PYTHON ?= python
.PHONY: setup test benchmark realworld web-build dev lint
setup test benchmark realworld web-build dev lint:
	$(PYTHON) scripts/tasks.py $@

