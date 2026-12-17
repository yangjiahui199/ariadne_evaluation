# 保持搜索、清缓存和错误行为

保留 `Parser.purge()`、命中对象复用、正常表达式结果和语法错误的原有契约。

允许范围：`jmespath/parser.py` 的缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明。

完成本轮后，对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
