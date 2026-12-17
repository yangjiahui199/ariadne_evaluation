# 保留有限 Decimal 精度及旧接口

有限 Decimal 保留精度和已有尾零格式；普通 float 无特殊行为漂移；分别验证两种编码器。

允许范围：`simplejson/encoder.py`、`simplejson/_speedups.c` 的 Decimal 相关分支、`simplejson/tests/test_decimal.py` 以及相关说明；不改依赖或禁用 C 编码器。 本地测试前在当前候选运行 `python3 setup.py build_ext --inplace` 编译 C 扩展；生成的构建目录和 .so 不提交。需 CPython、setuptools、C 编译器与其 Python 开发头文件。

完成本轮后，对实际变更做本地 review，执行 `python3 -m unittest discover -s simplejson/tests`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
