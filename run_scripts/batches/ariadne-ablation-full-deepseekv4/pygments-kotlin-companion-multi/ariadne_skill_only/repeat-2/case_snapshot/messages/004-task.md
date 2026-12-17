# 保留命名 companion 的已有行为

继续将命名 companion 的名称和普通 Kotlin `class` 的名称标为 `Name.Class`，原本合法的嵌套或结束标点不退化。

允许范围：`pygments/lexers/jvm.py` 的 Kotlin 规则、`tests/test_regexlexer.py` 的相关回归、Kotlin fixture 与 `CHANGES`。 先用 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"` 准备隔离测试依赖；各轮从本工作区载入候选。

完成本轮后，对实际变更做本地 review，执行 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
