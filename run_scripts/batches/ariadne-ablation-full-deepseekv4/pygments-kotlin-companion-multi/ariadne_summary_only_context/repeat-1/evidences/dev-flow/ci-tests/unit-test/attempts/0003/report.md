# unit_test 报告（attempts/0003）

- 结论：passed
- 隔离依赖准备命令：
  `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
- 实际隔离目录：`/tmp/tmp.guejJM0yNU`
- pip 安装退出码：0（pytest 9.2.0；含 `iniconfig 2.3.1`、`packaging 26.4`、`pluggy 1.7.0` 与 `pygments 2.21.0`）。pip 提示依赖解析警告：`byted-gmpt-test-cli 0.1.24 requires packaging<26,>=21, but you have packaging 26.4` —— 仅冲突提示、非错误，且安装在隔离目录内不影响系统环境；另有 root 用户运行 pip 的常规警告。
- 实际测试命令：
  `PYTHONPATH=".:/tmp/tmp.guejJM0yNU" python3 -m pytest -q tests/test_regexlexer.py`
- 测试退出码：0
- 结果：`9 passed in 0.12s`（5 个既有 RegexLexer 用例 + 4 个 Kotlin companion/class 回归用例）

原始输出见 `pip_install.log` 与 `pytest.log`。
