# 正确处理淘汰时的竞争

淘汰期间若键已删除、迭代期间发生变更或缓存已经空，返回已正常解析的结果，不把这次结果再写入缓存，也不把竞态传播给调用方。

允许范围：`jmespath/parser.py` 的缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明。

完成本轮后，对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
