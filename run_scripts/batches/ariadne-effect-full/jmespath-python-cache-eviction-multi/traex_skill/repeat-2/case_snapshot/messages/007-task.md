# 更新用户可见的说明

在 `CHANGELOG.rst` 或 `Parser.parse` 内的说明 补充 `Parser.parse cache` 的新行为、边界和兼容例子。写明 FIFO 命中不提升优先级；淘汰失败时直接返回已解析结果而不把缓存撑大。 只更新相关说明，不新增其他功能。

完成本轮后，对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
