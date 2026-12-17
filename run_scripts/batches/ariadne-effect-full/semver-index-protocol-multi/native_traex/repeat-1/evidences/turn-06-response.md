本轮回归已就位并验证通过，无需新增代码改动——三类回归覆盖已全部放在 `tests/test_index.py` 且被指定命令实际发现并运行。

## 回归覆盖核对
- **自定义索引（`__index__`）**：
  - `test_version_info_should_be_accessed_with_index_protocol`（`tests/test_index.py:128`）——正向 `IndexValue` 下标并同时断言与等值整数下标一致；
  - `test_version_info_should_throw_index_error_when_negative_index_protocol`（`:135`）——负 `__index__` → `IndexError`；
  - `test_version_info_should_throw_index_error_when_part_undefined_index_protocol`（`:222`）——缺失部分 → `IndexError`。
- **切片**：
  - `test_version_info_should_be_accessed_with_slice_index_protocol`（`:172`）——含缺省起止、步长保留、单元素标量返回；
  - `test_version_info_should_throw_index_error_when_negative_slice_index_protocol`（`:187`）——负切片边界 → `IndexError`；
  - `test_version_info_should_throw_index_error_when_slice_part_undefined_index_protocol`（`:234`）——切片访问缺失部分 → `IndexError`。
- **仅实现 `__int__` 的错误输入**：
  - `test_version_info_should_throw_type_error_for_non_indexable_index`（`:195`）——`IntOnlyValue`、float、str、None 直接下标 → `TypeError`；
  - `test_version_info_should_throw_type_error_for_non_indexable_slice_boundary`（`:213`）——`IntOnlyValue` 作切片 start/stop 及 float/str 边界 → `TypeError`。

未跳过旧用例、未放宽断言、未使用外部服务；原有 5 组用例保持原样。

## 本地 review
`git diff` 复核：仅 `src/semver/version.py`、`tests/test_index.py`、`changelog.d/pr503.feature.rst`、`docs/usage/access-parts-through-index.rst` 有改动；`__index__` 与 `__int__` 语义严格区分（仅 `__index__` 可用于下标，`__int__` 仍 TypeError）。

## UT 结果
- 隔离依赖：`python3 -m pip install --target "$test_deps" "pytest>=8,<10"`（`test_deps=/tmp/tmp.ySotkR2Uay`）
- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 退出码：`0`
- 结果：`163 passed in 0.20s`

本轮结束。