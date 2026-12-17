#!/usr/bin/env bash
# Unit test (ci_test stage) commands and evidence. test_deps=/tmp/tmp.aQFj9gM6KQ (fresh isolated deps this round)
set -u
test_deps="/tmp/tmp.aQFj9gM6KQ"
cd "/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/tablib-headerless-stack-multi/ariadne_full/repeat-2/workspace"

# 0) Isolated test dependencies installed into a fresh mktemp dir (this round).
#    Install command (task-required):
#      test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
#    Coverage tool added afterwards for the unit_test stage coverage measurement:
#      python3 -m pip install --target "$test_deps" coverage
#    Installed: pytest 9.2.0, xlrd 2.0.2, odfpy 1.4.1, openpyxl 3.1.5, coverage 7.18.0.

# 1) Required unit test command (first run). Text/exit/result saved as
#    first-pytest.command / plain_pytest.exitcode / pytest-output.txt.
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack

# 2) Required local build command. Text/exit/result saved as
#    compileall.command / compileall.exitcode / compileall-output.txt.
python3 -m compileall -q src/tablib

# 3) Required unit test command (second run). Text/exit/result saved as
#    second-pytest.command / plain_pytest-2.exitcode / pytest-output-2.txt.
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack

# 4) Coverage measurement (same pytest selection, under coverage.py with branch data).
#    COVERAGE_FILE is pinned into this attempt directory to keep the workspace clean.
COVERAGE_FILE="artifacts/dev-flow/ci-tests/unit-test/attempts/0006/.coverage" \
  PYTHONPATH="src:$test_deps" python3 -m coverage run --source=src/tablib --branch \
  -m pytest -o addopts= -q tests/test_tablib.py -k stack
PYTHONPATH="src:$test_deps" python3 -m coverage report -m
PYTHONPATH="src:$test_deps" python3 -m coverage json -o coverage.json
PYTHONPATH="src:$test_deps" python3 -m coverage xml -o coverage.xml
