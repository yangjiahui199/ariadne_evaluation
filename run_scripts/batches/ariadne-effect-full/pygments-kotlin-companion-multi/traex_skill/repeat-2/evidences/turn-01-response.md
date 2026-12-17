已收到。我已了解这份背景：Kotlin 词法器进入对象头部状态后可能一直期待类名，而匿名 companion 的 `{` 应结束该状态，否则后续标记会被误当作类名。后续改动将仅限 `pygments/lexers/jvm.py` 的 Kotlin 规则、`tests/test_regexlexer.py` 相关回归、Kotlin fixture 与 `CHANGES`，并保持依赖及不相关行为不变。

本轮不进行任何代码修改，也不启动外部任务。等你给出下一步指示。