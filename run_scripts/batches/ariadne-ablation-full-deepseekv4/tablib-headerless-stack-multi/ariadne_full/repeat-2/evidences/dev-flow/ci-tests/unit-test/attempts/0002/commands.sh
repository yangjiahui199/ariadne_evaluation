#!/usr/bin/env bash
# Unit test (ci_test stage) commands and evidence. test_deps=/tmp/tablib-testdeps.CDlvbS
set -u
test_deps="/tmp/tablib-testdeps.CDlvbS"
cd "/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/tablib-headerless-stack-multi/ariadne_full/repeat-2/workspace"

# 1) Isolated test dependencies were prepared in an earlier round and reused here
#    (pytest 9.2.0 + xlrd/odfpy/openpyxl/coverage present in $test_deps).
#    Original install command for provenance:
#      test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl coverage pytest-cov

# 2) Required unit test command (exit code recorded separately).
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack

# 3) Coverage measurement (same pytest selection, under coverage.py with branch data).
PYTHONPATH="src:$test_deps" python3 -m coverage run --source=src/tablib --branch -m pytest -o addopts= -q tests/test_tablib.py -k stack
PYTHONPATH="src:$test_deps" python3 -m coverage report -m
PYTHONPATH="src:$test_deps" python3 -m coverage json -o coverage.json
PYTHONPATH="src:$test_deps" python3 -m coverage xml -o coverage.xml
