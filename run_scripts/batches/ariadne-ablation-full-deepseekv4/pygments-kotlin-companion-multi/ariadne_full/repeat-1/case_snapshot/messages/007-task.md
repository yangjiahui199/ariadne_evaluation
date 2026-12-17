# 更新用户可见的说明

在 `CHANGES` 补充 `KotlinLexer companion object state` 的新行为、边界和兼容例子。记录 Kotlin 匿名 companion 的状态结束行为，不声称修改命名 companion 或其他 JVM 语言。 只更新相关说明，不新增其他功能。

完成本轮后，对实际变更做本地 review，执行 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
