PYTHON ?= python
.PHONY: setup test benchmark realworld web-build dev lint package llm-baseline
setup test benchmark realworld web-build dev lint package llm-baseline:
	$(PYTHON) scripts/tasks.py $@

