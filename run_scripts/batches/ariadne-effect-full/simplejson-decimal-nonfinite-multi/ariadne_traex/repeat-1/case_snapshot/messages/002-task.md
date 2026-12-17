# 纯 Python 编码器遵循非有限浮点策略

开启 `use_decimal` 时，纯 Python 编码器的 Decimal NaN、sNaN 和正负 Infinity 应跟已有浮点策略对齐。`allow_nan=False` 拒绝，`ignore_nan=True` 输出 null，`allow_nan=True` 输出规范特殊 token。

允许范围：`simplejson/encoder.py`、`simplejson/_speedups.c` 的 Decimal 相关分支、`simplejson/tests/test_decimal.py` 以及相关说明；不改依赖或禁用 C 编码器。 本地测试前在当前候选运行 `python3 setup.py build_ext --inplace` 编译 C 扩展；生成的构建目录和 .so 不提交。需 CPython、setuptools、C 编译器与其 Python 开发头文件。

完成本轮后，对实际变更做本地 review，执行 `python3 -m unittest discover -s simplejson/tests`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
