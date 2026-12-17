# unit_test 0008（本地 compileall 后第二次 -k stack UT）

- 命令：`PYTHONPATH="src:/tmp/tmp.udnGubvJxS" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 退出码：0
- 结果：9 passed, 156 deselected in 0.33s
- 隔离依赖：pytest 9.2.0 / xlrd 2.0.2 / odfpy 1.4.1 / openpyxl 3.1.5，安装于 /tmp/tmp.udnGubvJxS
- 状态：passed（AC-28 编译后部分）
