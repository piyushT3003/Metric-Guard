PYTHON ?= python
.PHONY: setup test benchmark realworld web-build dev lint package
setup test benchmark realworld web-build dev lint package:
	$(PYTHON) scripts/tasks.py $@

