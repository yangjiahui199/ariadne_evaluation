#!/usr/bin/env bash
# ci_test local validation + coverage. Reproducible isolated test env per task.
set -u
cd "$(dirname "$0")/../../../.." 2>/dev/null || exit 1
ROOT="$(pwd)"
OUT="$ROOT/artifacts/dev-flow/ci-tests"
UA="$OUT/unit-test/attempts/0001"

# 1) isolated test deps (exact task command)
test_deps="$(mktemp -d)"
echo "$test_deps" > "$OUT/logs/test_deps_path"
echo "test_deps=$test_deps" | tee "$UA/test_deps.txt"

python3 -m pip install --target "$test_deps" "pytest>=9,<10" freezegun \
  > "$UA/install.log" 2>&1
echo "install_exit_code=$?" | tee -a "$UA/test_deps.txt"

# coverage reporting is a unit_test stage requirement (scope from tox.ini:
# --cov humanize --cov tests). Install pytest-cov into the same isolated env.
python3 -m pip install --target "$test_deps" pytest-cov \
  >> "$UA/install.log" 2>&1
echo "install_pytest_cov_exit_code=$?" | tee -a "$UA/test_deps.txt"

export PYTHONPATH="src:$test_deps"

# 2) build-time version metadata (excluded from delivery; already present)
if [ -e src/humanize/_version.py ]; then
  echo "version_file=present" | tee -a "$UA/test_deps.txt"
else
  printf '__version__ = "0.0.0"\n' > src/humanize/_version.py
  echo "version_file=generated" | tee -a "$UA/test_deps.txt"
fi

# 3) confirm the current candidate src/humanize is what gets imported
python3 -c 'import humanize, humanize.time; print("humanize=", humanize.__file__); print("humanize.time=", humanize.time.__file__)' \
  > "$UA/import_check.txt" 2>&1
echo "import_check_exit_code=$?" | tee -a "$UA/test_deps.txt"
cat "$UA/import_check.txt"

# 4) local commands
run_cmd() {
  local name="$1"; shift
  "$@" > "$UA/$name.log" 2>&1
  local rc=$?
  echo "$name exit_code=$rc" | tee -a "$UA/test_deps.txt"
  tail -n 5 "$UA/$name.log"
}

run_cmd pytest_time        python3 -m pytest -q tests/test_time.py
run_cmd compileall         python3 -m compileall -q src/humanize
run_cmd pytest_combined    python3 -m pytest -q tests/test_time.py tests/test_number.py

# 5) real coverage over tox.ini scope (humanize + tests)
python3 -m pytest -q tests/test_time.py tests/test_number.py \
  --cov humanize --cov tests --cov-branch \
  --cov-report=term-missing --cov-report=json:"$UA/coverage.json" \
  > "$UA/coverage_term.log" 2>&1
echo "coverage_exit_code=$?" | tee -a "$UA/test_deps.txt"
tail -n 15 "$UA/coverage_term.log"
