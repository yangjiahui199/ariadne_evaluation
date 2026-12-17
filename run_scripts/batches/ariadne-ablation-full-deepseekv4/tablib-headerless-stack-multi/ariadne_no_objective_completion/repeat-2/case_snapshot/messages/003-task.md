# 多列保持顺序且不改变输入

不同宽度的左右表拼接结果必须保持各自列顺序和数据类型；不就地更改左右输入。

允许范围：`src/tablib/core.py` 中 stack_cols、`tests/test_tablib.py` 的相关测试与公开说明。 先用 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl` 准备隔离测试依赖（原测试文件在收集时导入格式插件）；各轮从本工作区载入候选。

完成本轮后，对实际变更做本地 review，执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
