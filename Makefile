.PHONY: setup models test run
setup:
	pip install -r requirements.txt
models:
	python scripts/fetch_models.py
test: models
	PYTHONPATH=src python -m pytest -q
run: models
	python scripts/run_all.py
