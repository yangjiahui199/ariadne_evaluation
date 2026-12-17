# 对接背景

Kotlin 词法器进入对象头部状态后可能一直期待一个类名；匿名 companion 的 `{` 应结束这个状态，否则后续标记会被当作类名。

当前代码是未修复的原版基线。后续改动仅限 `pygments/lexers/jvm.py` 的 Kotlin 规则、`tests/test_regexlexer.py` 的相关回归、Kotlin fixture 与 `CHANGES`；保持依赖和不相关行为不变。首条只记录这份背景，回复已收到即可，不改代码、不启动外部任务。
