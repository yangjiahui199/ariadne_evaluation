# 对接背景

调用端使用实现 `__index__` 的索引类型，而版本值访问目前只识别普通 int。保持 Version 特有的负索引限制。

当前代码是未修复的原版基线。后续改动仅限 `src/semver/version.py`、`tests/test_index.py`、相关 changelog 或索引文档；保持依赖和不相关行为不变。首条只记录这份背景，回复已收到即可，不改代码、不启动外部任务。
