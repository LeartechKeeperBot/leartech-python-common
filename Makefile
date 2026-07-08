.PHONY: install test lint typecheck
install:
	uv sync || pip install -e ".[dev]"
test:
	PYTHONPATH=src pytest tests/ -q
lint:
	ruff check src tests && ruff format --check src tests
typecheck:
	mypy src
