# rule_review — 完整候选工件本地 review（第 5 轮，full-CI 范围）

## 结论

**passed** — 候选工件（业务源码 + 测试 + 文档）的完整差异全部落在项目业务范围内，未触及任何禁止文件/禁止路径，未修改依赖与构建配置，`build/` 与 `simplejson/_speedups*.so` 未被版本库跟踪；非有限 Decimal 三策略、sNaN 归一、有限 str() 语义、float 无漂移、双后端一致均与实现逐条一致，无虚构/夸大。

## 候选范围与基线

- 本次为完整 CI 范围（rule_review → unit_test → compile → deploy → functional_test），与任务要求一致（本轮不再受 docs-only 约束 C6 限制）。
- `git diff --name-only` 相对 HEAD（`7767de2b` Benchmark baseline）实际改动 6 个文件：

| 文件 | 说明 |
| --- | --- |
| `CHANGES.txt` | Unreleased 段：非有限 Decimal 三策略 + 有限无变化 + float 无漂移 + 兼容性示例（文档） |
| `index.rst` | dumps/dump/JSONEncoder 参数段 + Infinite and NaN 示例（文档） |
| `simplejson/__init__.py` | `dumps()`/`dump()` 的 allow_nan/use_decimal/ignore_nan 三段 docstring（仅文档） |
| `simplejson/encoder.py` | `JSONEncoder.__init__` docstring + 新增 `decimalstr` + 4 处 Decimal 分支改走 `_decimalstr`（运行实现） |
| `simplejson/_speedups.c` | 新增 `encoder_encode_decimal` + 前向声明 + 键/值分支接入（运行实现） |
| `simplejson/tests/test_decimal.py` | 新增非有限/有限/float 回归用例（测试） |

## 禁止目录 / 禁止文件核对

- 依赖与构建配置未改：`setup.py`、`pyproject.toml` 未出现在 `git diff` 中（约束 C2）。
- `.github/`、`README.rst`、`conf.py`、`scripts/`、`LICENSE.txt` 等均未改动。
- 构建产物未提交：`build/`、`simplejson/_speedups*.so` 在 `.gitignore` 中（`*.so`、`/build`），`git ls-files` 无任何 `build/` 或 `.so` 跟踪项，`git status --porcelain` 无 build/.so 条目。
- 未禁用 C 编码器：`simplejson/encoder.py` 保留 `if c_make_encoder is not None: _iterencode = c_make_encoder(...)`；本地实测 `c_make_encoder is make_encoder == True`、`c_make_scanner is make_scanner == True`。

## 实现正确性分析

### 纯 Python 后端（`simplejson/encoder.py`）

- 新增 `decimalstr(o, allow_nan, ignore_nan, _is_nan, _is_infinite)`：`is_nan` → `'NaN'`（sNaN 的 `is_nan()` 为 True，故 sNaN 归一为 NaN）、`is_infinite` → 按符号 `'Infinity'`/`'-Infinity'`，有限分支 `return str(o)` 保留完整精度与尾零；随后 `ignore_nan` → `'null'`、`not allow_nan` → `ValueError`。语义与既有 `floatstr` 对齐。
- 4 处 Decimal 分支（list 值、dict 键、dict 值、顶层）统一由 `str(value)` 改为 `_decimalstr(value)`。

### C 后端（`simplejson/_speedups.c`）

- 新增 `encoder_encode_decimal`：`is_finite` 真 → `PyObject_Str(obj)`；否则按 `allow_or_ignore_nan` 走 `Py_None`（ignore）或 `JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity`（allow，`is_nan` 归一 sNaN、`is_signed` 区分 -Infinity）；`!allow_or_ignore_nan` 抛 `ValueError`。
- 键分支 `encoder_stringify_key` 与值分支 `encoder_listencode_obj` 均接入。

## 文档与实现一致性（逐条比对）

| 文档表述 | 实现行为 | 一致 |
| --- | --- | --- |
| 有限 Decimal 输出 = `str(value)`、保留精度/尾零、不转 float | Python `decimalstr` 有限分支 `return str(o)`；C `if (finite) return PyObject_Str(obj)` | ✅ |
| `allow_nan=True` → `NaN`/`Infinity`/`-Infinity`，sNaN 归一 `NaN` | Python `_is_nan`→`'NaN'`、`_is_infinite` 按符号；C `is_nan()`→`JSON_NaN`、`is_signed()`→`±Infinity` | ✅ |
| `ignore_nan=True` → `null` | Python `if ignore_nan: text='null'`；C `JSON_IGNORE_NAN`→`Py_None` | ✅ |
| 默认 `allow_nan=False` → `ValueError` | Python `elif not allow_nan: raise ValueError`；C `!allow_or_ignore_nan` 抛错 | ✅ |
| 纯 Python 与 C 后端一致 | 双后端语义对齐，接线实测均 True | ✅ |
| 旧接口/默认值不变（`use_decimal=True`/`allow_nan=False`/`ignore_nan=False`） | `JSONEncoder.__init__` 默认值未变 | ✅ |
| 普通 float 编码无漂移 | `floatstr`/`encoder_encode_float` 未变 | ✅ |

## 文档示例实测

```
OK json.dumps(Decimal('10.00')) -> '10.00'
OK json.dumps(Decimal('1E+2')) -> '1E+2'
OK json.dumps(Decimal('NaN'), allow_nan=True) -> 'NaN'
OK json.dumps(Decimal('sNaN'), allow_nan=True) -> 'NaN'
OK json.dumps(Decimal('Infinity'), allow_nan=True) -> 'Infinity'
OK json.dumps(Decimal('-Infinity'), allow_nan=True) -> '-Infinity'
OK json.dumps(Decimal('Infinity'), ignore_nan=True) -> 'null'
OK json.dumps(Decimal('NaN'), ignore_nan=True) -> 'null'
OK json.dumps(Decimal('NaN')) raises ValueError (default allow_nan=False)
ALL_DOC_EXAMPLES_MATCH
```

纯 Python 路径（`_toggle_speedups(False)`）对有限/sNaN(allow_nan)/Infinity(ignore_nan) 输出与 C 路径一致。

## 结论

review 范围内未发现阻断性违规。候选工件与任务规则、禁止文件/目录约束、依赖约束一致，进入单元测试阶段。
