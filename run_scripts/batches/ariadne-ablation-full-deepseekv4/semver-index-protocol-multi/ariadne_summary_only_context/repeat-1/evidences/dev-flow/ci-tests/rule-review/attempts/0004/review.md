# Rule Review — semver-index-protocol（attempt 0004，本轮本地 review + UT）

## 结论：通过（passed）

## 本轮变更范围

`git diff`（基线 HEAD=2ddf8c46）已跟踪修改仅 3 个文件，另有 1 个新增 changelog：

- `src/semver/version.py`（+23/-6，`__getitem__` 支持 `__index__` 协议）
- `tests/test_index.py`（+204/-0，新增 `Version.__getitem__` 回归）
- `docs/usage/access-parts-through-index.rst`（+39，文档）
- `changelog.d/pr513.feature.rst`（新增，未跟踪）

全部落在允许路径内（`src/semver/version.py`、`tests/test_index.py`、`docs/usage/access-parts-through-index.rst`、`changelog.d/`），无范围外源码/配置改动。`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工作流基础设施与产物，不属候选变更。

## 需求三场景覆盖核对（本次任务确认点）

1. **实现 `__index__` 的自定义索引访问**：覆盖。
   - `test_version_info_should_be_accessed_with_index_object`（7 例）：`version_info[_Indexable(i)] == expected`，且显式断言 `version_info[indexable] == version_info[indexable.__index__()]`，验证 `operator.index` 等价性。
   - 越界 `test_version_info_should_throw_index_error_for_out_of_range_index_object`（3 例）、负数 `test_version_info_should_throw_index_error_for_negative_index_object`（2 例）。
2. **切片访问**：覆盖。
   - 既有 `test_version_info_should_be_accessed_with_slice_object`（15 例，含正/负 step）。
   - 新增 `test_version_info_should_be_accessed_with_slice_index_objects`（8 例，start/stop 为 `_Indexable`、单侧 None、正/负 step），并断言归一化后与 `slice(int_start, int_stop, step)` 结果一致。
   - `test_version_info_slice_index_objects_returns_single_element`（3 例）、空切片（2 例）、负切片边界（3 例）、非 int 切片（2 例）。
3. **仅实现 `__int__`（未实现 `__index__`）的错误输入并按预期报错**：覆盖。
   - `test_version_info_should_throw_type_error_for_int_only_index_object`：`_IntOnly(0)` 作下标 → `pytest.raises(TypeError)`。
   - `test_version_info_should_throw_type_error_for_int_only_slice_index_objects`（2 例）：`slice(_IntOnly(0), 2)` / `slice(0, _IntOnly(2))` → `pytest.raises(TypeError)`。

## 实现正确性核对

- 非 slice 分支 `index = operator.index(index)` 后 `slice(index, index + 1)`：实现 `__index__` 的对象与整数下标走同一路径；`operator.index` 只调用 `__index__`，不会回退 `int()`，故 `__int__`-only 对象抛 `TypeError`。满足。
- slice 分支对非 None 的 `start`/`stop` 调用 `operator.index(...)` 重建 `slice(start, stop, index.step)`，`step` 原样透传（文档化行为）。满足。
- 负直接下标/负切片边界经归一化后进入同一 `index.start < 0 or index.stop < 0` 校验 → `IndexError("Version index cannot be negative")`；缺失部分经 `filter(lambda p: p is not None, ...)` 后空结果 → `IndexError("Version part undefined")`。既有用例全部保留并通过，无放宽。满足。
- `import operator` 为标准库，无新增运行时依赖；`typing.SupportsIndex` 需 Python>=3.8，项目 `requires-python>=3.10` 满足。满足。

## 断言未放宽核对

`tests/test_index.py` 本次 diff 为纯新增（+204/-0），未修改/删除既有用例（原 93 行不变）。既有断言（`== expected`、`pytest.raises(IndexError, match=...)`）原样保留；新增用例使用带 `match` 的正则异常断言与显式等价断言，属收紧而非放宽。

## 收集与执行核对（真实运行，attempt 0004）

- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 退出码：`0`
- 结果：`165 passed in 0.22s`，`--collect-only` 报告 `165 tests collected`。
- `-rA` 复核：全部 `PASSED`，`skipped=0`、`xfailed=0`、`failed=0`——旧用例未被跳过，新增用例被收集并执行。

## 外部服务核对

用例仅使用 `Version.parse` 与内存辅助类 `_Indexable`/`_BadIndexable`/`_IntOnly`，无网络、无子进程、无文件 IO、无真实外部服务。隔离依赖仅 `pip install --target "$test_deps" "pytest>=8,<10"`（本地安装 pytest 9.2.0，满足区间），未引入任何外部服务。满足。

## 本轮范围

仅 `rule_review` + `unit_test`；未执行 compile/deploy/functional_test，未提交平台任务，未执行 AB/CD。

## 判定

`rule_review`: passed，无违规。
