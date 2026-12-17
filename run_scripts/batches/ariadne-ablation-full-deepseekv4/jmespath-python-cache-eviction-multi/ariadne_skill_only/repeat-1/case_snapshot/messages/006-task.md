# 新增本需求的自动化回归

为 `Parser.parse cache` 补上可由 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行的回归。在 tests/test_parser.py 增补缓存顺序及模拟 KeyError/RuntimeError 的回归，不改写测试全局状态。 不用跳过旧用例、放松断言或用真实外部服务。

完成本轮后，对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
