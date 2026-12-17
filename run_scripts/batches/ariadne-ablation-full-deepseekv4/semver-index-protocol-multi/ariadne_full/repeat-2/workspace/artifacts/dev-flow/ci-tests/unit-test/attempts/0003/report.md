# 单元测试结果（隔离 pytest>=8,<10；含直接下标与切片 __index__ 用例及边界用例）

- plan_id：`semver-index-protocol-multi`
- 阶段：`unit_test`
- attempt：`0003`
- 结论：**passed**

## 依赖准备

命令（任务指定精确命令）：

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- 实际 `test_deps` 目录：`/tmp/tmp.ndTaHSaBMr`（见 `test_deps_path.txt`）
- pip install 退出码：**0**（成功安装 pytest 9.2.0，满足 `>=8,<10`）
- 原始输出：`pip_install.log`（含一条系统级 `byted-gmpt-test-cli` 的 packaging 版本冲突提示，与 `--target` 隔离安装无影响，不阻断）

覆盖率工具（附加、只读、属 UT 口径）：`python3 -m pip install --target "$test_deps" "coverage>=7,<8"`，退出码 0，见 `pip_coverage.log`。

## 执行命令（任务指定精确命令，AC-5.2、AC-6.2）

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

即 `PYTHONPATH="src:/tmp/tmp.ndTaHSaBMr" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`

## 结果

- 退出码：**0**（`exit_code.txt`）
- 测试结果：**176 passed in 0.24s**（`pytest.log`）
- 覆盖 `tests/test_index.py`（含直接下标与切片 start/stop 的 `__index__` 用例，及仅 `__int__`/非索引类型 TypeError、负索引 IndexError、缺失部分 IndexError 边界用例）与 `tests/test_compare.py`（回归只读）

## 覆盖率（真实测量，口径：src/semver/version.py）

运行指定的 pytest 命令于 coverage.py（`--source=semver`）下，取唯一被改动的生产文件 `src/semver/version.py` 汇总：

- statement 覆盖率：**60.13%**（190/316）
- line 覆盖率：**60.13%**（190/316）
- branch 覆盖率：**42.45%**（45/106）

原始证据：`coverage.txt`（全量文本报告）、`coverage.json`（逐文件 JSON）、`coverage_scope.txt`（口径说明）。

覆盖口径说明：本任务与 plan.json 未给定覆盖率阈值，任务指定命令未携带 `--cov`；按 stages.md「没有给定阈值时报告真实覆盖率，不编造『达到某个要求』」口径如实报告。`coverage_passed=true` 仅表示不存在未满足的阈值门禁，不表示达成任何未指定阈值。

## 结论

`unit_test = passed`（隔离 pytest 安装成功；指定 pytest 命令退出码 0；命令/退出码/结果证据已保存）。
