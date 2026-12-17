#!/usr/bin/env bash
# Isolated test dependencies + unit test run (local review & UT only).
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1

# 1) Prepare isolated test dependencies
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"

# 2) Run the unit tests from this workspace with the isolated deps
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
