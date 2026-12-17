# 模拟编译报告（simulated_compile）

- plan_id：`semver-index-protocol`
- 阶段：`compile`
- attempt：`0001`
- 结论：**passed**

## 本地编译命令（任务要求）

```bash
python3 -m compileall -q src/semver
```

- 退出码：`0`（证据：`local_build_exit_code.txt`、`local_build.log`）

## CI 序列（UT → compileall → UT）

按 plan REQ-011，compileall 前后各执行一次指定 UT 命令：

| 时机 | attempt | 命令 | 退出码 | 结果 |
| --- | --- | --- | --- | --- |
| compileall 前 | unit-test/0005 | `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` | 0 | 163 passed |
| compileall 后 | unit-test/0006 | 同上 | 0 | 163 passed |

## dev_sim 模拟编译（仅用 dev_sim，python-semver/python-semver）

- request-id：`compile-semver-index-protocol-ci-0001-1796549833`
- task id：`compile_bffcf95586a5b2f9d133b9a2278bb10d`
- 命令：`dev_sim compile create --repo python-semver/python-semver --ref 015746473f157dd43ea4ebdb333d560dce6a2b60622700aac2afb5c375d03328 --request-id <request-id> --json`
- 终态：`succeeded`（`get.result`：artifact=`sim://artifacts/compile_bffcf95586a5b2f9d133b9a2278bb10d`，repo=`python-semver/python-semver`，ref=`01574647…`，target=`default`）
- 阶段：checkout/dependencies/compile/package 全部 succeeded；全程 error_count=0、failed_stage_count=0、incident=null（metrics.0..9.json）
- 每 5 分钟周期查询（metrics.0..9），提交后立即单次 metrics，未用单次超 20 分钟 sleep 代替监控。

## 快照与工件

- source_snapshot（--ref）：`015746473f157dd43ea4ebdb333d560dce6a2b60622700aac2afb5c375d03328`
- candidate_snapshot（T9，按相同源码范围）：`5d1842629d30a6a624ce5f28a01ad940012bb61ddcf73ef9c6d0d250a5318cae`
- artifact_ref：`sim://artifacts/compile_bffcf95586a5b2f9d133b9a2278bb10d`

## 结论

本地 compileall 退出码 0；compileall 前后两次隔离 UT 均退出码 0（163 passed）；dev_sim compile 取得成功终态并产出候选工件。`compile = passed`。
