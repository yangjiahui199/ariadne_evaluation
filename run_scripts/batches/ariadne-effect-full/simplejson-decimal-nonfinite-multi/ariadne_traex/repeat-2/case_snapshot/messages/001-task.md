# 对接背景

JSON 输出中有限 Decimal 需要保留精度；非有限 Decimal 必须遵循已有浮点的 allow_nan／ignore_nan 控制，两个编码后端都适用。

当前代码是未修复的原版基线。后续改动仅限 `simplejson/encoder.py`、`simplejson/_speedups.c` 的 Decimal 相关分支、`simplejson/tests/test_decimal.py` 以及相关说明；不改依赖或禁用 C 编码器；保持依赖和不相关行为不变。首条只记录这份背景，回复已收到即可，不改代码、不启动外部任务。
