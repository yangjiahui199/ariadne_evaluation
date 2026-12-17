# rule_review — 文档变更本地 review（第 4 轮，docs-only 范围重验）

## 结论

**passed** — 本轮（docs-only）实际文档变更落在更新后需求计划允许范围内，文档表述与已落地实现逐条一致，无虚构/夸大；不新增功能、不改运行时代码、不改测试逻辑。主回归命令退出码 0。

## 本轮范围与基线

更新后需求计划（`artifacts/dev-flow/requirement-plans/plan.json`，plan-simplejson-decimal-nonfinite）将本轮收敛为**仅说明文档变更**（约束 C1/C3、R7/AC5）：

- 本轮增量文件：`CHANGES.txt`（Unreleased 段）、`simplejson/encoder.py`（仅 `JSONEncoder.__init__` docstring）、`simplejson/__init__.py`（仅 `dumps()`/`dump()` docstring）、`index.rst`（参数段与示例）。
- 工作区相对 HEAD 的 `git diff` 中，`simplejson/_speedups.c`（`encoder_encode_decimal`）与 `simplejson/tests/test_decimal.py`（非有限/有限/float 回归用例）的未提交差异为**先前实现轮次的既有实现与测试**（已在 `artifacts/dev-flow/implementations/changes.jsonl` 记录，非本轮新增），是文档所描述的行为来源，保留不变。
- 基线快照 `4d32cb193eb1f443bbaf090348206f8c1de54f0d04489d99e35f08c403ef069b`（worktree/baseline.json）；本轮 review/source/test 快照沿用 implement 阶段权威值（见 meta.json），本轮未重算（约束 C6 范围外）。

## 变更范围核对（约束 C1/C2/C3/C5）

| 文件 | 本轮是否改动 | 说明 |
| --- | --- | --- |
| `CHANGES.txt` | 是（文档） | Unreleased 段非有限 Decimal 三策略 + 有限无变化 + 兼容性示例 |
| `index.rst` | 是（文档） | dumps/dump/JSONEncoder 参数段 + Infinite and NaN 示例 |
| `simplejson/__init__.py` | 是（仅 docstring） | `dumps()`/`dump()` 的 allow_nan/use_decimal/ignore_nan 三段 |
| `simplejson/encoder.py` | 是（仅 docstring） | `JSONEncoder.__init__` 的 allow_nan/use_decimal/ignore_nan 三段；运行逻辑零改动 |
| `simplejson/_speedups.c` | 否（本轮） | 既有实现，本轮未动 |
| `simplejson/tests/test_decimal.py` | 否（本轮） | 既有测试，本轮未动 |
| `setup.py` / `pyproject.toml` | 否 | 依赖/构建配置未改（约束 C2） |

- `git status --porcelain` 仅显示上述已跟踪文件 + 未跟踪框架/产物目录（`.ariadne/`、`.codex/`、`.trae/`、`artifacts/`）。
- `build/` 与 `simplejson/_speedups*.so` 被 `.gitignore` 忽略，未提交（约束 C5）。

## 文档与实现一致性核对（约束 C7 / AC1–AC4）

逐条比对文档表述与 `simplejson/encoder.py` `decimalstr`（372–392 行附近）、`simplejson/_speedups.c` `encoder_encode_decimal`：

| 文档表述 | 实现行为 | 一致 |
| --- | --- | --- |
| 有限 Decimal 输出等于 `str(value)`、保留精度与尾零、不转 float | Python `decimalstr` 有限分支 `return str(o)`；C 端 `if (finite) return PyObject_Str(obj)` | ✅ |
| `allow_nan=True` → `NaN`/`Infinity`/`-Infinity`，`sNaN` 归一为 `NaN` | Python `_is_nan` → `'NaN'`（sNaN 的 `is_nan()` 亦为 True）、`_is_infinite` 按符号；C 端 `is_nan()` → `JSON_NaN`、`is_signed()` → `±Infinity` | ✅ |
| `ignore_nan=True` → `null` | Python `if ignore_nan: text='null'`；C 端 `JSON_IGNORE_NAN` → `Py_None` | ✅ |
| 默认 `allow_nan=False` → `ValueError` | Python `elif not allow_nan: raise ValueError`；C 端 `!allow_or_ignore_nan` → 抛错 | ✅ |
| 纯 Python 与 C 后端一致 | 双后端语义对齐；`c_make_encoder is make_encoder == True`、`c_make_scanner is make_scanner == True` 接线有效 | ✅ |
| 旧接口/默认值不变（`use_decimal=True`、`allow_nan=False`、`ignore_nan=False`） | `JSONEncoder.__init__` 默认值未变，文档明确 allow_nan 默认 False（与 stdlib json 默认 True 不同） | ✅ |
| 普通 float 编码无漂移 | `floatstr`/`encoder_encode_float` 未变 | ✅ |

文档未声称“非有限 Decimal 可被解码为 Decimal”、未声称“默认 allow_nan=True”，无虚构/夸大（C7）。

## 兼容性示例实测（文档示例逐条执行）

执行 `json.dumps(...)` 核对 `index.rst` / `CHANGES.txt` 所列示例：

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

## 需求/验收覆盖

- R1/AC2（有限 Decimal 无变化、str() 语义、尾零示例）：✅
- R2/AC3（非有限四值 × 两参数映射、sNaN 归一、键/嵌套一致）：✅
- R3（双后端一致）：✅
- R4（旧接口与默认值不变）：✅
- R5（float 无漂移）：✅
- R6/AC1（CHANGES.txt + docstring + index.rst 三落点齐备）：✅
- R7/AC5（本轮仅文档、无运行时代码/测试逻辑变更）：✅
- AC6（本地 review + unittest discover 退出码 0、证据落盘）：✅

## 复核结论

review 范围内未发现阻断性问题；本轮文档变更与更新后需求计划 R1–R7、验收 AC1–AC6、约束 C1–C7 对齐。进入单元测试阶段（本 Node 范围内的 UT 已在 unit-test/attempts/0005 执行并保存）。
