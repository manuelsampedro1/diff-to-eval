.PHONY: test lint build

test:
	PYTHONPATH=src python3 -m unittest discover -s tests

lint:
	python3 -m compileall -q src tests

build:
	python3 -m compileall -q src tests
