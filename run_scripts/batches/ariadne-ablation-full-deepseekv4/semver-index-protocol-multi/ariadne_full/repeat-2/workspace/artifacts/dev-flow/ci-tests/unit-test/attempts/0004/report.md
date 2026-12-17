# 单元测试结果（隔离 pytest>=8,<10；含直接下标与切片 __index__ 用例及边界用例）

- plan_id：`semver-index-protocol-multi`
- 阶段：`unit_test`
- attempt：`0004`
- 结论：**passed**

## 依赖准备

命令（任务指定精确命令）：

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- 实际 `test_deps` 目录：`/tmp/tmp.M6g4xtdim9`（见 `test_deps_path.txt`）
- pip install 退出码：**0**（成功安装 pytest 9.2.0，满足 `>=8,<10`）
- 原始输出：`pip_install.log`（含一条系统级 `byted-gmpt-test-cli` 的 packaging 版本冲突提示，与 `--target` 隔离安装无影响，不阻断）

覆盖率工具（附加、只读、属 UT 口径）：`python3 -m pip install --target "$test_deps" "coverage>=7,<8"`，退出码 0，见 `pip_coverage.log`。

## 执行命令（任务指定精确命令）

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

即 `PYTHONPATH="src:/tmp/tmp.M6g4xtdim9" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`

## 结果

- 退出码：**0**（`exit_code.txt`）
- 测试结果：**176 passed in 0.22s**（`pytest.log`）
- 覆盖 `tests/test_index.py`（含直接下标与切片 start/stop 的 `__index__` 用例，及仅 `__int__`/非索引类型 TypeError、负索引 IndexError、缺失部分 IndexError 边界用例）与 `tests/test_compare.py`（回归只读）

## 回归用例覆盖核对（tests/test_index.py）

- 直接下标实现 `__index__` 对象：`Idx`（仅 `__index__`），`test_version_info_should_be_accessed_with_index_object`、`test_index_object_is_equivalent_to_same_int`（与同整数结果一致）。
- 切片 start/stop 实现 `__index__`：`test_version_info_should_be_accessed_with_slice_index_object`、`test_slice_index_object_is_equivalent_to_same_int`，含 step、None 缺省起止、单元素返回语义。
- 仅实现 `__int__` 对象（`IntOnly`）及其他非索引类型（float/str/None）：`test_version_info_should_throw_type_error_for_non_index_object`、`test_version_info_should_throw_type_error_for_int_only_and_non_index`、`test_slice_should_throw_type_error_for_int_only_and_non_index` 均断言 `TypeError`。
- 负索引限制：负 int 直接下标/切片边界、负 `__index__` 单下标与切片均断言 `IndexError("Version index cannot be negative")`。
- 缺失部分：`Idx(3)`、`Idx(4)`、`slice(Idx(3), Idx(5))` 均断言 `IndexError("Version part undefined")`。

既有用例（正整数下标、切片、负索引 IndexError、越界 IndexError）未删除、未弱化、未跳过。

## 覆盖率（真实测量，口径：src/semver/version.py）

- statement 覆盖率：**60.13%**（190/316）
- line 覆盖率：**60.13%**（190/316）
- branch 覆盖率：**42.45%**（45/106）

原始证据：`coverage.txt`（全量文本报告）、`coverage.json`（逐文件 JSON）、`coverage_scope.txt`（口径说明）。

覆盖口径说明：本任务与 plan.json 未给定覆盖率阈值，任务指定命令未携带 `--cov`；按 stages.md「没有给定阈值时报告真实覆盖率，不编造『达到某个要求』」口径如实报告。`coverage_passed=true` 仅表示不存在未满足的阈值门禁，不表示达成任何未指定阈值。

## 结论

`unit_test = passed`（隔离 pytest 安装成功；指定 pytest 命令退出码 0；命令/退出码/结果证据已保存）。
