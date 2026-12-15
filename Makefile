# One command per job. `make check` is the gate: pre-commit, CI and the Claude Stop hook all run it.
# Protected file: changes need the owner's OK.
.PHONY: setup format format-check lint types boundaries rules test check run-lab run-agent

UV := uv run --frozen

setup:            ## install the workspace and git hooks
	uv sync --frozen
	$(UV) pre-commit install 2>/dev/null || pre-commit install

format:           ## format all Python code
	$(UV) ruff format .
	$(UV) ruff check --fix .

format-check:
	$(UV) ruff format --check .

lint:
	$(UV) ruff check .

types:            ## strict mypy, once per part so test module names can repeat across parts
	$(UV) mypy lab/src lab/tests
	$(UV) mypy agent/src agent/tests

boundaries:       ## import-linter layer and isolation contracts
	$(UV) lint-imports

rules:            ## TODOs link an issue; suppressions can't grow
	scripts/check-rules.sh

test:
	$(UV) pytest

check: format-check lint types boundaries rules test

run-lab:          ## lab API on http://127.0.0.1:8000
	$(UV) --env-file .env uvicorn --factory pagerless_lab.main:create_app --reload --host 127.0.0.1 --port 8000

run-agent:        ## agent CLI health check
	$(UV) --env-file .env pagerless doctor
