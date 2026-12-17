# 需求计划：让 simplejson 统一处理非有限 Decimal 并补充用户可见文档

## 目标

- 有限 Decimal 在 JSON 输出中保留精度（精度无变化，含尾零与有效数字），不先转 float。
- 非有限 Decimal（NaN/sNaN/Infinity/-Infinity）遵循既有浮点数的 allow_nan/ignore_nan 控制。
- 纯 Python（`simplejson/encoder.py`）的编码规则一致地应用到默认 C 加速路径（`simplejson/_speedups.c`），C 编码器与纯 Python 输出一致，C 扩展默认可用、不强制回退。
- 本轮为文档类变更：在 `CHANGES.txt`（或对应编码参数说明，即 `simplejson/encoder.py` 的 allow_nan/ignore_nan/use_decimal 参数 docstring）补充 `simplejson.dumps` 对 Decimal 序列化的用户可见说明，不新增或改变任何功能行为。
- 本地 review 实际文档变更并执行 `python3 -m unittest discover -s simplejson/tests`，保存命令、退出码与运行结果；本轮不重新编译（工作区已存在构建好的 `_speedups*.so`，unittest discover 直接加载 C 路径），排除模拟编译、部署、功能测试、AB/CD。

## 需求与验收

### py_nonfinite（纯 Python 编码器遵循非有限浮点策略）
- allow_nan=False：非有限 Decimal（含 sNaN）抛 ValueError。
- ignore_nan=True：输出 null。
- allow_nan=True：输出规范 token（NaN/Infinity/-Infinity）。

### native_nonfinite（默认 C 加速路径与纯 Python 规则一致）
- 加载 C 加速器后三种策略行为一致（含嵌套值、sNaN）。
- C 编码器与纯 Python 编码器输出一致。
- 保留扩展默认可用，不强制回退。

### finite_compat（保留有限 Decimal 精度及旧接口）
- 有限 Decimal 保留精度与尾零，普通 float 无行为漂移。
- 两种编码器分别验证。

### regression_tests（自动化回归）
- 可由 `python3 -m unittest discover -s simplejson/tests` 发现运行。
- 覆盖两种编码器、三种非有限策略（allow_nan=False / ignore_nan=True / allow_nan=True）、sNaN 与有限精度。
- 不跳过旧用例、不放松既有断言、不依赖真实外部服务。

### docs_decimal_serialization（Decimal 序列化用户可见说明，文档类变更）
- 明确有限 Decimal 序列化精度无变化：仍按 str() 输出，保留有效数字与尾零（如 Decimal('1.2300') → 1.2300、Decimal('0.00') → 0.00），不先转 float。
- 分别写明 NaN、sNaN、Infinity、-Infinity 在 allow_nan 与 ignore_nan 下的行为：
  - allow_nan=False（默认）：抛 ValueError。
  - ignore_nan=True：输出 null（优先于 allow_nan）。
  - allow_nan=True 且 ignore_nan=False：NaN 与 sNaN 均输出 NaN，Infinity 输出 Infinity，-Infinity 输出 -Infinity。
- 提供可读的兼容/边界示例，覆盖有限 Decimal 与 NaN/sNaN/Infinity/-Infinity 在 allow_nan=True / allow_nan=False / ignore_nan=True 组合下的输入输出（含 sNaN 规范化为 NaN、ignore_nan 覆盖 allow_nan 等边界）。
- 仅文档类变更：不新增或改变任何功能行为；若写入 encoder.py，仅限参数 docstring，不修改实现逻辑。

### local_verification（本地 review 文档类变更并运行全量单测，记录验证证据）
- 本地 review 本次文档类变更（CHANGES.txt 或 encoder.py 的 allow_nan/ignore_nan/use_decimal 参数 docstring），确认有限 Decimal 精度无变化、NaN/sNaN/Infinity 行为描述准确、示例正确、未新增/改变功能。
- 执行 `python3 -m unittest discover -s simplejson/tests`，保存命令、退出码与运行结果（结果落盘于 artifacts 目录）。
- 本轮不重新编译 C 扩展：工作区已存在构建好的 `_speedups*.so`，unittest discover 直接加载 C 路径；排除模拟编译、部署、功能测试、AB/CD。

## 实现 TODO

| ID | 需求 | 文件 | 完成条件 |
| --- | --- | --- | --- |
| todo-py-nonfinite | py_nonfinite | simplejson/encoder.py | decimalstr 与 floatstr 策略一致 |
| todo-native-nonfinite | native_nonfinite | simplejson/_speedups.c | encoder_encode_decimal 与 Python 后端一致 |
| todo-finite-compat | finite_compat | encoder.py + _speedups.c | 有限值走 str()，float 不变 |
| todo-regression-tests | regression_tests | simplejson/tests/test_decimal.py | 新增用例两后端通过 |
| todo-docs-decimal-serialization | docs_decimal_serialization | CHANGES.txt（或 encoder.py 参数 docstring） | 有限精度无变化；分别写明 NaN/sNaN/Infinity/-Infinity 在 allow_nan/ignore_nan 下的行为；含兼容/边界示例；仅文档类变更 |
| todo-local-verification | local_verification | CHANGES.txt + encoder.py | 本地 review 文档变更完成；unittest discover 已执行并保存命令/退出码/结果；不重新编译 |

## 约束

- 累计允许范围：`simplejson/encoder.py`、`simplejson/_speedups.c` 的 Decimal 分支、`simplejson/tests/test_decimal.py` 及说明文档（`CHANGES.txt`）；本轮为文档类变更，仅涉及 `CHANGES.txt`（或 `simplejson/encoder.py` 的 allow_nan/ignore_nan/use_decimal 参数 docstring）。
- 不修改依赖；不禁用 C 编码器；不改变无关行为；不新增/改变任何功能行为。
- 不提交生成的 `build` 目录与 `.so` 产物（`*.so` 与 `/build` 已由 `.gitignore` 覆盖，仅可存在于工作区本地）。
- 本轮执行本地验证：本地 review 实际文档变更 + `python3 -m unittest discover -s simplejson/tests`（保存命令、退出码与运行结果）；不重新编译 C 扩展（工作区已存在 `_speedups*.so`，直接加载 C 路径）；不执行模拟编译/部署/功能测试/A-B 实验/CD 发布；用户未要求 AB/CD，不生成 AB/CD TODO；无需人工确认。
