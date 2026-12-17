# 新增本需求的自动化回归

为 `KotlinLexer companion object state` 补上可由 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 实际发现并运行的回归。把匿名、命名以及其后同一源文件的 Kotlin 声明都纳入可运行回归。 不用跳过旧用例、放松断言或用真实外部服务。

完成本轮后，对实际变更做本地 review，执行 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
