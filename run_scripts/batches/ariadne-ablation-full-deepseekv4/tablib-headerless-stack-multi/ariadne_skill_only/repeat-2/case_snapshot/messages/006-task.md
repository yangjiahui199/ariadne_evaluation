# 新增本需求的自动化回归

为 `Dataset.stack_cols` 补上可由 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` 实际发现并运行的回归。补双无表头、多列顺序、输入不可变和不兼容输入回归；测试名字包含 stack，确保被命令选中。 不用跳过旧用例、放松断言或用真实外部服务。

完成本轮后，对实际变更做本地 review，执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
