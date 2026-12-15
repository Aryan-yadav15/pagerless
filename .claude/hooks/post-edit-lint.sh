#!/usr/bin/env bash
# Auto-format + lint the file Claude just edited. Receives hook JSON on stdin.
# Never blocks when a tool is missing; exits 2 (feedback to Claude) on real lint errors.
set -uo pipefail

FILE=$(jq -r '.tool_input.file_path // empty' 2>/dev/null)
[ -z "$FILE" ] && exit 0
[ -f "$FILE" ] || exit 0
ROOT="${CLAUDE_PROJECT_DIR:-.}"
cd "$ROOT" || exit 0

fail() { echo "$1 found issues in $FILE — fix them before continuing." >&2; exit 2; }

case "$FILE" in
  *.py)
    if command -v uv >/dev/null 2>&1; then
      uv run --quiet ruff format "$FILE" >/dev/null 2>&1
      uv run --quiet ruff check --fix "$FILE" 2>&1 || fail "ruff"
    fi ;;
  *.tf|*.tfvars)
    command -v terraform >/dev/null 2>&1 && terraform fmt "$FILE" >/dev/null 2>&1 ;;
esac
exit 0
