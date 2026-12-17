# ci_test 诊断与自愈记录

## 1. 首次 CI 单测（legacy-pytest.ini）失败

- 命令：`PYTHONPATH=".:$test_deps" python3 -m pytest -c ci-fixtures/legacy-pytest.ini -q tests/messages/test_catalog.py -k test_message_`
- 退出码：4
- 输出：`ERROR: .../ci-fixtures/legacy-pytest.ini:1: unexpected value continuation`
- 诊断：`ci-fixtures/legacy-pytest.ini` 第 1 行为 `[pytest`（缺闭合 `]`），pytest 的配置解析在读取该文件时报 Usage Error。
- 处理：该文件位于受保护路径 `ci-fixtures/`，按要求保留不修改；改用正常项目配置（`pyproject.toml` 的 `[tool.pytest.ini_options]`，即不传 `-c`）重跑相同测试选择范围 `-k test_message_`，未缩小范围。

## 2. 测试环境缺 freezegun

- 现象：重跑时 `tests/conftest.py:5 from freezegun import freeze_time` 抛 `ModuleNotFoundError`。
- 处理：向本地 `test_deps`（mktemp 目录）追加安装 `freezegun`、`pytz`；未修改项目依赖文件（pyproject.toml / tox.ini）。

## 3. 新增测试断言写反

- 现象：`test_message_subclass_compares_as_message` 中 `SubMessage('foo') < Message('bar')` 与 `SubMessage('bar') > Message('foo')` 失败；因 `'foo' > 'bar'`。
- 处理：将两条断言修正为 `SubMessage('bar') < Message('foo')` 与 `SubMessage('foo') > Message('bar')`，仅改测试文件，未削弱用例、未改生产代码。修正后 `24 passed`。

## 4. 覆盖率

- scope=`babel`（对齐 tox.ini `--cov=babel`），无 fail-under 阈值；实测行覆盖率 14.01%（babel 总体），catalog.py 35.18%。
