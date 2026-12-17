# unit_test 报告（attempt 0001）

- 生成时间：2026-12-06T04:22:07Z
- source_snapshot：`49b012200be5907d5682865d51ea38903dd10a5134b42faea5e2263eaf462b4c`
- test_snapshot：`6c890e5b4cd74f37c735ca3d2ec0932edee392965167b5507ca25d82c059fcf3`

## 临时测试依赖

- 目标目录：`/tmp/tmp.KocRqgkaS2`（`mktemp -d` 生成，见 `/tmp/ci_test_deps_path.txt`）
- 安装命令：`python3 -m pip install --target "$test_deps" "pytest>=9,<10" pytest-mock`
- 安装结果：pytest 9.2.0、pytest-mock 3.17.0 及依赖 iniconfig/packaging/pluggy/pygments。
- `src/platformdirs/version.py` 缺失，已生成本地元数据 `__version__ = "0.0.0"`、`__version_tuple__ = (0, 0, 0)`（该文件被 `.gitignore` 忽略，不纳入交付）。

## 本地命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH="src:<test_deps>" python3 -m pytest -q tests/test_unix.py` | 0 | 877 passed |
| `python3 -m compileall -q src/platformdirs` | 0 | 无输出（成功） |
| `PYTHONPATH="src:<test_deps>" python3 -m pytest -q tests/test_unix.py tests/test_api.py` | 0 | 1281 passed, 11 skipped |

原始输出：`pytest_unix.out`（本目录）、`compileall.out`（compile attempt）、`pytest_local.out`（functional-test attempt）。

## 覆盖率

- statement_coverage_percent = 60.76
- branch_coverage_percent = 51.27
- 变更文件 unix.py = 99%
- 口径与 scope 见 `coverage-scope.md`；原始 `coverage-report.txt`、`coverage.json`。

## 结论

unit_test 通过：本地真实 UT 退出码 0，回归覆盖 LF/CRLF/EOF 尾反斜杠与不跨记录拼接，真实覆盖率已记录。
