.PHONY: lint ruff typecheck check-format format test docs duplication file-length dashes all

format:
	ruff format .

check-format:
	ruff format --check .

lint:
	pylint deribit_wrapper

ruff:
	ruff check .

typecheck:
	mypy

test:
	pytest --cov=deribit_wrapper --cov-report=term-missing

docs:
	pydocstyle deribit_wrapper

duplication:
	npx --yes jscpd@5.4.2 .

file-length:
	bash .github/scripts/check-file-length.sh

dashes:
	python .github/scripts/check_dashes.py

all: lint ruff typecheck check-format test docs duplication file-length dashes
