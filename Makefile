PY := .venv/bin/python
EMBEDDER ?= auto   # auto | ollama | local

.PHONY: setup ingest eval test ask clean

setup:
	python3 -m venv .venv
	$(PY) -m pip install -q --upgrade pip
	$(PY) -m pip install -q -r requirements.txt

ingest:
	$(PY) ingest.py --embedder $(strip $(EMBEDDER))

eval:
	$(PY) eval.py

test:
	$(PY) -m pytest -q

ask:
	$(PY) ask.py "$(Q)"

clean:
	rm -rf index .pytest_cache __pycache__
