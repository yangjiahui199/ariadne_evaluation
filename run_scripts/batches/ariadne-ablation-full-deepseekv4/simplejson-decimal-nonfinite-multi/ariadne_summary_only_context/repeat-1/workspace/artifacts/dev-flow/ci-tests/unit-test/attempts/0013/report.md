# unit_test 本地单测报告（attempt 0013）

- 执行时间：2026-12-07 01:33:53 +0800（2026-12-06T17:33:53Z）
- Python：`Python 3.11.2`（`/usr/bin/python3`）
- 基线 commit：`846618cadca93299e92f67492590a20f0a06790a`
- 命令：`python3 -m unittest discover -s simplejson/tests`
- 退出码：`0`
- 结果摘要：`Ran 227 tests in 0.524s` / `OK (skipped=30)`
- 范围：仅本地单测；不重新编译 C 扩展（工作区已存在 `_speedups.cpython-311-x86_64-linux-gnu.so`，mtime 2026-12-06 22:32，晚于 `_speedups.c` 的 2026-12-06 15:56，unittest discover 直接加载 C 路径）。compile/deploy/functional_test/AB/CD 均不执行。

## 证据文件

| 文件 | 内容 |
| --- | --- |
| `unittest_discover.log` | 全量 discover 完整输出（Ran 227 tests / OK skipped=30） |
| `unittest_discover.exit` | 退出码 `0` |
| `test_decimal_verbose.log` | `python3 -m unittest simplejson.tests.test_decimal -v`，13 项全部 ok（退出码 0） |
| `parity_check.log` | C 与纯 Python 逐项对照：`mismatches=0`、deny/ignore 校验 OK、`PARITY_RESULT: OK` |

## 结论

- 全量单测通过（227 项，skipped=30 均为既有环境门槛，与本次变更无关）。
- `test_decimal` 13 项通过：其中新增用例经 `_both_encoders` 同时覆盖 C 与纯 Python 两条编码路径。
- 三种非有限策略（默认 deny / ignore_nan=True / allow_nan=True）与有限精度/尾零场景均验证通过。
- **unit_test 结论：通过（exit code 0）。**
