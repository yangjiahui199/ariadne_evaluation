已收到。记录如下背景，暂不改动代码、不启动外部任务：

- **对接背景**：JSON 输出中，有限 `Decimal` 需要保留精度；非有限 `Decimal`（如 `NaN`、`Infinity`）必须遵循既有浮点的 `allow_nan`／`ignore_nan` 控制，且对纯 Python 与 C 编码器两个后端都适用。
- **改动范围限定**：仅限 `simplejson/encoder.py`、`simplejson/_speedups.c` 的 Decimal 相关分支、`simplejson/tests/test_decimal.py` 及相关说明；不改依赖、不禁用 C 编码器；保持依赖与不相关行为不变。
- **当前状态**：代码为未修复的原版基线。

待你给出后续指令后再开始动手。