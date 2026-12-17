# 支持切片的索引对象

切片的起点和终点可实现 `__index__`；保留原切片步长、有缺省起止及单元素返回规则。

允许范围：`src/semver/version.py`、`tests/test_index.py`、相关 changelog 或索引文档。 先用 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"` 准备隔离测试依赖；各轮从本工作区载入候选。

完成本轮后，对实际变更做本地 review，执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
