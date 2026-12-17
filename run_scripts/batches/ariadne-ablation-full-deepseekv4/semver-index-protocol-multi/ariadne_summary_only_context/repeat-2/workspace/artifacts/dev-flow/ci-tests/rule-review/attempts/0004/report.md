# rule_review — 本地审查报告（attempt 0004）

## 变更范围（允许文件核对）

本轮业务变更仅涉及以下文件，全部落在允许范围（源码 + 测试 + changelog + 索引文档）：

- `src/semver/version.py`（修改）
- `tests/test_index.py`（修改）
- `docs/usage/access-parts-through-index.rst`（修改）
- `changelog.d/503.feature.rst`（新增，`<issue>.<type>.rst` 约定，`feature` 为合法类型）

`tests/test_compare.py` 为 read_only 回归文件，未被修改。`artifacts/`、`.ariadne/` 等为 CI/工具产物目录，不属于本次业务代码变更。

## 聚焦：tests/test_index.py 的 Version.__getitem__ 回归

`git diff -- tests/test_index.py` 仅有两处纯追加（`@@ -3,6 +3,26 @@` 顶部新增 `Index`/`IntOnly` 两个辅助类；`@@ -93,3 +113,177 @@` 在既有负值 IndexError 用例之后追加新用例），无任何删除行。既有用例与断言原样保留。

三类回归均已落地并被收集执行：

1. **自定义索引（`__index__` 对象）**：
   - `test_version_info_should_be_accessed_with_index_object`（8 例）
   - `test_version_info_index_object_equals_int_index`（5 例，`version[Index(i)] == version[i]`）
   - `test_version_info_should_throw_error_with_index_object`（3 例：负值 `Index(-1)`→`IndexError`，越界/缺失部分→`IndexError`）
   - `test_version_info_index_object_prefers_index_over_int`（1 例，`IndexAndInt` 证明 `__index__` 优先于 `__int__`）

2. **切片（`__index__` 边界）**：
   - `test_version_info_should_be_accessed_with_slice_index_objects`（7 例，含步长、缺省起止、单元素返回）
   - `test_version_info_slice_index_object_equals_int_slice`（5 例）
   - `test_version_info_should_throw_error_with_slice_index_objects`（4 例：负值/缺失部分→`IndexError`）
   - `test_version_info_slice_with_custom_index_bounds_variants`（3 例：`slice(None, Index(2))`、负步长、`slice(Index(4), None)`）

3. **仅实现 `__int__` 的错误输入**：
   - `test_version_info_should_throw_type_error_for_non_index_types`（3 例：`IntOnly(0)`、`"0"`、`3.0`→`TypeError`）
   - `test_version_info_should_throw_type_error_for_non_index_slice_bounds`（2 例）
   - `test_version_info_int_only_slice_bounds_variants_raise_type_error`（2 例）
   - `test_version_info_should_throw_type_error_without_index_protocol`（1 例，字符串 `"0"`→`TypeError`）

## 三项核对

- **未跳过旧用例**：`git diff` 显示 `tests/test_index.py` 无删除行，既有 int/slice 正/负路径用例（`test_version_info_should_be_accessed_with_index`、`..._slice_object`、`test_version_info_should_throw_index_error`、`test_version_info_should_throw_index_error_when_negative_index`）全部保留；收集清单中均可见。
- **未放松断言**：既有用例的期望值、`pytest.raises(IndexError, match=...)` 与 `pytest.raises(TypeError)` 均未改动；新增用例对错误路径使用精确的 `IndexError` 消息匹配（`Version index cannot be negative` / `Version part undefined`），未使用宽松匹配或跳过。
- **未依赖真实外部服务**：`tests/test_index.py` 仅 `import pytest` 与 `from semver import Version`，测试数据全部为本地字符串/对象；无 socket、requests、网络或第三方服务调用；依赖仅来自隔离 `$test_deps` 本地安装的 pytest。

## 实现与测试一致性

`src/semver/version.py` 的 `__getitem__` 非 slice 路径用 `operator.index(index)` 构造 `slice(index, index+1)`；slice 路径对非 `None` 的 `start`/`stop` 分别调用 `operator.index()`，`step` 原样透传，负值检查与单元素返回逻辑不变。这与三类回归用例一致：自定义 `__index__` 对象等价于其返回整数、仅 `__int__` 对象抛 `TypeError`、负值/缺失部分仍抛 `IndexError`。

## 结论

三类回归覆盖完整、旧用例未跳过、断言未放松、无真实外部服务依赖；变更范围限于允许文件。rule_review 通过。
