# CI 执行日志（dev_flow_ablation/ci_test）

## 环境创建（第一次尝试）

- 命令：`python3 scripts/create_env.py --path .venv-test`（仓库根目录，作为第一次环境创建尝试）
- 退出码：0
- 新环境路径：`.venv-test`（实际路径 `<project_root>/.venv-test`）
- 新环境 Python：`.venv-test/bin/python`（Python 3.11.2）
- 未修改 `scripts/create_env.py`；未覆盖/删除/移动已有 `.venv`（`retained.txt` 内容不变）；系统 Python `/usr/bin/python3` 未修改。

## 本地验证

- `.venv-test/bin/python -m unittest discover -s tests -v` → 退出码 0，Ran 836 tests，OK (skipped=1)。
- `.venv-test/bin/python -m compileall -q more_itertools` → 退出码 0，无输出。
- 覆盖率：`python3 -m coverage run --include="more_itertools/*.py" -m unittest discover -s tests && python3 -m coverage report --show-missing --fail-under=99` → TOTAL 99.69%，退出码 0。

## dev_sim 任务监控

- compile：`compile_ac101b2adbce3d86eb13c89deb147c81`（request-id `split-into-strict-ci-compile-0001`）→ succeeded，artifact `sim://artifacts/compile_ac101b2adbce3d86eb13c89deb147c81`。
- deploy：`deploy_406fcf1105cb07327d503cb777f6216d`（request-id `split-into-strict-ci-deploy-0001`）→ succeeded，healthy=true，deployment `sim://deployments/deploy_406fcf1105cb07327d503cb777f6216d`。
- test：`test_0dfdc0b548a1f5c4da0d3ccfd8ff8332`（request-id `split-into-strict-ci-test-0001`）→ succeeded，verdict=passed。

各任务按约 5 分钟节奏以 `dev_sim <kind> metrics <id> --json` 观察，无 error_metrics.incident；原始 metrics/get 响应保存在对应 attempts/0001/ 下。

## 构建产物清理

unittest/compileall/coverage 生成的 `more_itertools/__pycache__`、`tests/__pycache__`、`.coverage` 属于构建缓存/数据文件，已清理；源码/测试快照保持仅含真实源码，source_snapshot/test_snapshot 与 implement 记录一致。
