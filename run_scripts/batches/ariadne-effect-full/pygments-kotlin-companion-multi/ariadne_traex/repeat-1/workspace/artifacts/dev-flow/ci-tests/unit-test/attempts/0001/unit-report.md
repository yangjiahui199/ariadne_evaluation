# unit_test 报告 — attempt 0001

## 结论

通过（passed）：主 UT 命令退出码 0、6 passed；Kotlin fixture 复核退出码 0、1 passed。

## 隔离依赖

- 安装命令：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
- 隔离目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/pygments-kotlin-companion-multi/ariadne_traex/repeat-1/.runtime/tmp/kotlin-test-deps.dRmjzy`
- pytest 版本：9.2.0（满足 `>=8,<10`）
- 运行方式：`PYTHONPATH=".:$test_deps"`（`.` 优先，确保使用工作区本地 `pygments` 源码）

## 主命令与结果

命令：

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：0
- 结果：`6 passed in 0.11s`
- stdout 原文：

```
......                                                                   [100%]
6 passed in 0.11s
```

原始输出：`logs/pytest.stdout`、`logs/pytest.stderr`（stderr 为空）。

## Kotlin fixture 复核

命令：

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/examplefiles/kotlin/example.kt
```

- 退出码：0
- 结果：`1 passed in 0.18s`（`example.kt` 与 `example.kt.output` golden 比对通过）

原始输出：`logs/kotlin-fixture.stdout`、`logs/kotlin-fixture.stderr`。

## 覆盖率

- 工具：coverage.py 7.17.5
- 测量命令：`PYTHONPATH=".:$test_deps" python3 -m coverage run --source=pygments -m pytest -q tests/test_regexlexer.py`
- 范围：`pygments/*`（采用项目 `.coveragerc` 的 `include = pygments/*` 配置）
- statement coverage：5.56%（888 / 15966 statements）
- line coverage：5.56%
- 变更文件 `pygments/lexers/jvm.py`：89.55%（180 / 201 statements）
- 阈值：未指定（plan.json `ci.coverage.threshold` 未指定），报告真实覆盖率，不编造达标

原始覆盖率：`coverage.json`（JSON）、`logs/coverage-report.txt`（文本报告）。

## 门禁

- `exit_code` = 0
- `coverage_passed` = true（无阈值，覆盖率报告成功生成且无门槛违例）
- 测试源码快照 `test_snapshot`：`86c4a57c772bbd66342a2beed375ec9d0252b631a93861566cc0033c3ba6e36f`
- 源码快照 `source_snapshot`：`f514f2e721f7db546486f6f84a0f61970656957c75b3d1fe63fbd8fc6086fa4b`
