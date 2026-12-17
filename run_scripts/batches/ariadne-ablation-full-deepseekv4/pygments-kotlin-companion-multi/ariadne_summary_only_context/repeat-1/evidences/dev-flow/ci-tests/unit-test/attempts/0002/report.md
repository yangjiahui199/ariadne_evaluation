# unit_test 报告（attempts/0002）

- 结论：passed
- 隔离依赖准备命令：
  `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
- 实际隔离目录：`/tmp/tmp.4NbJ3ceHlA`
- pip 安装退出码：0（pytest 9.2.0；含 `packaging 26.4` 与系统包 `byted-gmpt-test-cli` 的依赖解析警告，仅警告非错误）
- 实际测试命令：
  `PYTHONPATH=".:/tmp/tmp.4NbJ3ceHlA" python3 -m pytest -q tests/test_regexlexer.py`
- 测试退出码：0
- 结果：`7 passed in 0.12s`（5 个既有正则词法用例 + 2 个新增 Kotlin companion 回归用例）

原始输出见 `pip_install.log` 与 `pytest.log`。
