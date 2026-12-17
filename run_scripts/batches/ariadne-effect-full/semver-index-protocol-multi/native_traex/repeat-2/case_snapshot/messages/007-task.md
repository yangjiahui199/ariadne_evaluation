# 更新用户可见的说明

在 `src/semver/version.py` 的 __getitem__ docstring 或相关索引文档 补充 `Version.__getitem__` 的新行为、边界和兼容例子。展示 `__index__` 与普通整数等价，切片边界同样支持，负位置仍拒绝。 只更新相关说明，不新增其他功能。

完成本轮后，对实际变更做本地 review，执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
