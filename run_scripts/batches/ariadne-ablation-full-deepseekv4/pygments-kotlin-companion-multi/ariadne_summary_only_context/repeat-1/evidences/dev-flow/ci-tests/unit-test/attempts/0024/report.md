# unit_test attempt 0024

- 阶段: unit_test（隔离依赖安装 + 两条本地 pytest + 覆盖率）
- 执行时间: 2026-12-07T12:39:33Z（UTC，本轮按 Completion 反馈补齐 must 级证据）
- 隔离测试依赖目录: `/tmp/tmp.YziKpJsi17`（`test_deps=$(mktemp -d)` 创建，目录存在，见 test_deps_dir.txt）

## 1. 隔离依赖安装（must 级证据：AC-11）

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- 安装退出码: 0（pip_install.log 末尾 `pip install exit=0`）
- 安装结果: `Successfully installed iniconfig-2.3.1 packaging-26.4 pluggy-1.7.0 pygments-2.21.0 pytest-9.2.0`
- 安装的 pytest 版本: 9.2.0（满足 `>=8,<10`）
- 完整安装输出已保存于 `pip_install.log`（含 `pip install exit=0`）
- `$test_deps` 目录存在记录已保存于 `test_deps_dir.txt`（`dir exists: yes` + `ls -la` 输出，含 `pytest/`、`_pytest/`、`bin/`、`pygments/` 等目录）

## 2. 隔离依赖被实际使用（must 级证据）

以 `PYTHONPATH=".:$test_deps"` 运行后，pytest 实际从隔离目录解析：

```text
pytest.__version__= 9.2.0
pytest.__file__= /tmp/tmp.YziKpJsi17/pytest/__init__.py
pytest in sys.path= ['/tmp/tmp.YziKpJsi17']
```

证明 `python3 -m pytest` 使用的是隔离目录 `/tmp/tmp.YziKpJsi17` 中的 pytest（`pytest.__file__` 落在 `$test_deps` 内），而非系统 pytest。原始输出见 `pytest_import_proof.txt`。

## 3. 两条本地 pytest 均以 `PYTHONPATH=".:$test_deps"` 运行（must 级证据：AC-6/AC-13）

命令原文（两条一致）：

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

实际展开（`test_deps=/tmp/tmp.YziKpJsi17`）：

```bash
PYTHONPATH=".:/tmp/tmp.YziKpJsi17" python3 -m pytest -q tests/test_regexlexer.py
```

- 第 1 条（unit_test 本地命令）：exit_code=0，`11 passed in 0.09s`，完整输出见 `pytest.log`
- 第 2 条（functional_test 本地命令，同一命令）：exit_code=0，`11 passed in 0.10s`，完整输出见 `functional_pytest.log`

## 4. 覆盖率（真实测量，无阈值）

coverage.py 7.17.5（`--branch --include=pygments/lexers/jvm.py`），scope=pygments/lexers/jvm.py（本轮受评源码）：

- statement 覆盖率: 89.55%（180/201 覆盖，缺 21 语句）
- branch 覆盖率: 0%（14 个分支均未命中，正则 lexer 相关分支未被本组测试触发）
- report 的 Cover 列（语句+分支合并）: 83.72%（180/(201+14)）

无覆盖率阈值，因此不构成门禁失败；11 个用例全部通过。原始报告见 `coverage_report.txt` 与 `coverage.json`。

## 结论

passed：隔离依赖安装成功（退出码 0）、隔离 pytest 被实际使用、两条 pytest 命令均以 `PYTHONPATH=".:$test_deps"` 运行并 11 passed、退出码 0，覆盖率按真实口径记录。
