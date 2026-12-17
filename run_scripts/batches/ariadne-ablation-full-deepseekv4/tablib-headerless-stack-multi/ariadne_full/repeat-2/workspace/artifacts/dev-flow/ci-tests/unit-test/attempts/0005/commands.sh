#!/usr/bin/env bash
# Unit test (ci_test stage) commands and evidence. test_deps=/tmp/tmp.AnaZm3DBzM (reused intact isolated deps)
set -u
test_deps="/tmp/tmp.AnaZm3DBzM"
cd "/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/tablib-headerless-stack-multi/ariadne_full/repeat-2/workspace"

# 本轮任务要求的固定单元测试命令（退出码另存为 plain_pytest.exitcode）。
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
