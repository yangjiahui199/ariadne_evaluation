#!/usr/bin/env bash
# Isolated test dependencies + unit test + coverage (local review & UT only).
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1

# 1) Prepare isolated test dependencies (fresh mktemp dir, per plan).
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"

# 2) Run the unit tests from this workspace with the isolated deps (exact
#    command required by the plan; `-o addopts=` disables .pytest.ini coverage/
#    doctest addopts).
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py

# 3) Measure coverage over the same test set, over the project coverage scope
#    (semver package, branch=True per .coveragerc).
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="src:$test_deps" python3 -m coverage run --rcfile=.coveragerc -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
python3 -m coverage report -m
python3 -m coverage json
