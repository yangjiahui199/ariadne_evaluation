# 编译（完整 CI 轮）：本地 compileall + dev_sim 模拟编译

- plan_id：`semver-index-protocol-multi`
- 阶段：`compile`
- attempt：`0001`（完整五阶段 CI 轮首次编译）
- 结论：**passed**

## 1. 本地构建命令（local_build_required=true）

```text
python3 -m compileall -q src/semver
```

- 退出码：`0`（`-q` 无输出）
- 隔离 pytest 前后均执行指定命令且退出码 0：
  - compileall 前：`PYTHONPATH="src:/tmp/tmp.EH6HweAEVL" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` → 退出码 0，`176 passed in 0.22s`
  - compileall 后：同命令 → 退出码 0，`176 passed in 0.23s`

## 2. dev_sim 模拟编译（python-semver/python-semver）

- create：`dev_sim compile create --repo python-semver/python-semver --ref 993d78b5cf960916a9cabf0b4f738044d5c2ffaa0bbaf9785e38a9a72d9c56b0 --request-id ci0007-compile-20261206T101830Z --json`
- task_id：`compile_fb10ebed0970a5144ce5933bb13b74d2`
- 终态：`succeeded`（4/4 stages succeeded，error=null）
- 参数核对：`repo=python-semver/python-semver`、`ref=993d78b5...`（= source_snapshot）、`target=default`
- artifact：`sim://artifacts/compile_fb10ebed0970a5144ce5933bb13b74d2`

## 3. 监控记录

- 提交后立即单次 `metrics`（queued，无故障），随后每约 5 分钟查询一次（metrics_2..metrics_8），全程 `error_count=0`、`incident=null`，无需要停止或自愈的故障。
- 终态经 `metrics`（progress 100、4/4）与 `get`（status=succeeded、result.artifact 及参数）双重核验。

## 证据

- `compileall_command.txt` / `compileall.log` / `compileall_exit_code.txt`
- `pytest_before_command.txt` / `pytest_before.log` / `pytest_before_exit_code.txt`
- `pytest_after_command.txt` / `pytest_after.log` / `pytest_after_exit_code.txt`
- `create.json` / `metrics_1..8.json` / `get_final.json` / `request_id.txt` / `task_id.txt` / `artifact.txt`
