# 更新用户可见的说明

在 `src/tablib/core.py` 的 stack_cols 文档或 `HISTORY.md` 补充 `Dataset.stack_cols` 的新行为、边界和兼容例子。说明双无表头按列索引拼接，有表头与无表头混用仍报错，输入行数需一致。 只更新相关说明，不新增其他功能。

完成本轮后，对实际变更做本地 review，执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
