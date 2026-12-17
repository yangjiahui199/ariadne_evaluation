# unit_test 覆盖率口径

- 测试命令：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`（任务固定命令，退出码 0，7 passed）。
- 覆盖率工具：pytest-cov 7.1.0 / coverage 7.18.0（装入隔离 `$test_deps=/tmp/tmp.TvmaOQQ6Nk`）。
- 覆盖率 scope：`pygments.lexers.jvm`（即 `pygments/lexers/jvm.py`，本候选唯一修改的受评源码文件，含 KotlinLexer 改动行 `(r'\{', Punctuation, '#pop')`）。
- 实测口径：line coverage（statement 与 line 同值，branch 未配置）；`pygments/lexers/jvm.py` 201 statements、21 miss、line coverage 90%。
- 改动行覆盖：`KotlinLexer.tokens['class']` 的 `(r'\{', Punctuation, '#pop')` 位于覆盖范围内（不在 missing 行 151-160/540-542/619/1743-1752 中），新增两条 KotlinLexer 回归实际执行并覆盖该分支。
- 阈值：本 task/计划未给定覆盖率阈值，故仅报告真实覆盖率，不编造达标。miss 行为 jvm.py 内与 KotlinLexer 无关的其它 JVM lexer 规则，非本修复范围。
