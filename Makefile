PY ?= .venv/bin/python
SV ?= .venv/bin/stemvid

.PHONY: install test lint examples clean
install:
	python3 -m venv .venv && .venv/bin/pip install -e '.[all,dev]'
test:
	$(PY) -m pytest -q
lint:
	.venv/bin/ruff check .
examples:
	cd examples/binary-search && ../../$(PY) make_materials.py && ../../$(SV) ingest && ../../$(SV) run --strict
	cd examples/ohms-law && ../../$(PY) make_materials.py && ../../$(SV) ingest && ../../$(SV) run --strict
clean:
	rm -rf examples/*/materials/* examples/*/work examples/*/out examples/*/site
