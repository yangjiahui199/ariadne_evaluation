# rule_review 本地静态 review 报告（attempt 0004）

- 基线 commit：`846618cadca93299e92f67492590a20f0a06790a`（`git rev-parse HEAD`）
- 工作区差异（`git diff --name-only`）：
  - `CHANGES.txt`
  - `simplejson/_speedups.c`
  - `simplejson/encoder.py`
  - `simplejson/tests/test_decimal.py`
- 范围：仅本地静态 review + 文档示例核验，未执行编译/部署/功能测试/AB/CD。

## 一、改动清单

| 文件 | 改动性质 | 要点 |
| --- | --- | --- |
| CHANGES.txt | 文档 | 新增 `Version 4.1.2` 条目，说明非有限 Decimal 的 allow_nan/ignore_nan 策略及有限精度示例 |
| simplejson/encoder.py | 文档 + 功能 | allow_nan/use_decimal/ignore_nan 参数 docstring 补充 Decimal 说明；新增 `decimalstr` 闭包；`_make_iterencode` 增加 `_decimalstr` 形参；4 处 `str(value)` → `_decimalstr(value)`（列表值、字典键、字典值、顶层对象） |
| simplejson/_speedups.c | 功能 | 新增 `encoder_encode_decimal`；`encoder_stringify_key` 与 `encoder_listencode_obj` 的 Decimal 分支改调该函数 |
| simplejson/tests/test_decimal.py | 测试 | 新增 `_both_encoders` 辅助（C/纯 Python 双路径）+ 7 个新用例 |

## 二、逐项核对结论

### 1. CHANGES.txt（文档）

- 版本号与日期：`Version 4.1.2 released 2026-12-06`，插入于 `4.1.1` 之前，位置正确。
- 描述准确性：`allow_nan=False`（默认）抛 `ValueError`、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token，均与实现一致。
- `sNaN` 规范化为 `NaN`：与 `decimalstr`（`o.is_nan()` 对 sNaN 返回 True）及 C 端 `is_nan` 分支一致。
- `ignore_nan=True` 覆盖 `allow_nan=True`：与两实现一致（Python 端先判 `ignore_nan`，C 端 `allow_or_ignore_nan & JSON_IGNORE_NAN` 分支先于 ALLOW）。
- 有限精度示例 `1.2300`/`0.00` 保留尾零：经 `doc_examples.log` 逐条核验，全部与运行结果一致（见 `doc_examples.log`）。
- 结论：**一致，无缺陷**。

### 2. simplejson/encoder.py

- docstring 变更仅为参数说明（allow_nan/use_decimal/ignore_nan），未改变签名与默认值（`use_decimal=True`、`allow_nan=False`、`ignore_nan=False` 均未变）。
- `decimalstr` 逻辑与 `floatstr` 结构对齐：先 `is_finite()` 走 `str(o)` 保留精度/尾零；再按 `is_nan()`/`>0` 定 token；最后 `ignore_nan`→`null`、`allow_nan=False`→`ValueError`。
- `_make_iterencode` 新增 `_decimalstr` 为第二个位置参数，调用点 `iterencode` 同步传入 `decimalstr`，4 处 Decimal 编码点全部改接 `_decimalstr`，无遗漏（顶层对象、列表值、字典值、字典键）。
- `decimalstr` 不依赖 `simplejson.encoder.Decimal` 模块级名（沿用 `import decimal` 的“避免 reload 问题”约定，用 `o.is_finite()` 等方法），与 `test_decimal_reload` 兼容。
- 结论：**一致，无缺陷**。

### 3. simplejson/_speedups.c

- 新增 `encoder_encode_decimal` 前向声明，两处 Decimal 分支（键、值）均改调该函数；有限值仍走 `PyObject_Str(obj)`，与原行为一致。
- 引用计数核对：`PyObject_CallMethod(...)` 得到的新引用经 `Py_DECREF` 释放；`is_finite/is_nan/is_signed` 返回值经 `PyObject_IsTrue` 取 int 并处理 `<0` 错误路径；`_encoded_const(state, Py_None)` 与 `Py_INCREF(text); return text;` 均返回新引用，无泄漏/悬挂。
- 与 Python 后端语义一致：`allow_nan=False` 且非有限 → `ValueError`；`ignore_nan` → `null`；`is_nan`（含 sNaN）→ `NaN`；否则 `is_signed` → `-Infinity`/`Infinity`。检查顺序（先 allow/ignore 门禁再判 NaN/符号）与 float 路径 `encoder_encode_float` 一致，行为等价。
- C89 语法：`encoder_encode_decimal` 内声明均位于各自块首（`int is_signed;` 位于 `else` 块首），无“声明后置语句”问题。
- 结论：**一致，无缺陷**。

### 4. simplejson/tests/test_decimal.py

- `_both_encoders` 先跑默认 C 编码器，再 `json._toggle_speedups(False)` 跑纯 Python 路径，`finally` 中 `_toggle_speedups(True)` 恢复，保证 `unittest discover` 单进程内两条编码路径都被覆盖。
- 新增 7 个用例覆盖：有限精度/尾零（顶层 + 嵌套）、非有限 allow_nan=True（含 sNaN 规范化）、默认 deny（含显式 allow_nan=False）、ignore_nan（含覆盖 allow_nan）、嵌套非有限、非有限键。
- 未跳过旧用例、未放松既有断言、未依赖外部服务；`has_speedups` 从 `simplejson.tests._helpers` 导入（符合 AGENTS.md）。
- 结论：**一致，无缺陷**。

## 三、边界处理核对

| 边界 | 结论 |
| --- | --- |
| `Decimal('sNaN')` | 两实现均走 `is_nan`，规范化为 `NaN`，不触发 sNaN 运算/比较（`str(sNaN)` 不会返回 `sNaN`，避免泄漏信号语义） |
| `Decimal('-Infinity')` | `is_nan=False`、`is_signed=True` → `-Infinity`，与 Python `o > 0` 分支等价 |
| 有限 Decimal 尾零/有效数字 | `1.2300`、`0.00`、`1234567890.1234567890` 等均按 `str()` 输出，未先转 float |
| 非有限 Decimal 作字典键 | 键路径同样遵循 allow_nan/ignore_nan，`allow_nan=False` 抛 `ValueError`，与 float 键一致 |
| `ignore_nan=True` 覆盖 `allow_nan=True` | 两实现均输出 `null` |
| Decimal 子类 | `PyObject_TypeCheck` / `isinstance` 覆盖子类，方法与 Python 后端同源 |

## 四、发现的真实缺陷或不一致

- **无真实缺陷。**
- 备注（非缺陷，既有行为）：`ValueError` 消息在 C 与纯 Python 路径存在既有措辞差异——C 端为 `"Out of range float values are not JSON compliant"`（无 `repr` 后缀），纯 Python 端为 `"Out of range float values are not JSON compliant: repr(o)"`。这与既有 float 路径（`encoder_encode_float` vs `floatstr`）完全一致，属于既有约定，未引入新问题，测试亦只断言异常类型。
- 备注（非缺陷，范围说明）：`simplejson/__init__.py` 中 `dump`/`dumps` 的顶层 docstring 仍只提“float”，未同步补充 Decimal 非有限策略说明；按需求计划 `docs_decimal_serialization` 的“CHANGES.txt 或 encoder.py 参数 docstring”口径，本轮已通过 CHANGES.txt + encoder.py docstring 满足，故不计为缺陷。

## 五、总体结论

- 4 个改动文件全部位于需求计划允许范围内，且与本轮“文档 + 实现 + 回归测试”特性一致。
- 纯 Python 与 C 加速编码器对有限/非有限 Decimal 的输出逐项一致（parity 校验 `mismatches=0`，见 `unit-test/attempts/0013/parity_check.log`）。
- **review 结论：通过（无真实缺陷或不一致）。**
