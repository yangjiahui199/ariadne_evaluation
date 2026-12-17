# functional_test 报告（attempt 0001）

- 状态：passed
- 平台任务：`test_12170567d295b2fcd8de904858e7e0e0`（request-id `ci-test-functional-20261128T021607Z-8da44403`）
- 参数：suite=`jp-multi-functional`、env=`jp-multi-test`、service=`jp-multi-cli`
- 终态：`succeeded`，progress 100%，prepare/execute/assertions/report 四阶段均 succeeded。
- verdict：`passed`
- report（CLI）：`sim://reports/test_12170567d295b2fcd8de904858e7e0e0`

## 本地功能测试（本轮要求）

- `make test`（`test/vendor/bats/libexec/bats test/cases` + `test/jp-compliance -d test/compliance/ -e ./jp`）退出码 0。
- bats `test/cases`：`1..62`，无 `not ok`（62 用例），1 处 `# skip`（`Large numbers are not printed with scientific notation`，既有 skip）。
- jp-compliance：输出 `OK`。
- 真实输出见 `local-test.log`。

## 原始证据

- `create.json`、`get.final.json`（终态）、`metrics.0.json`..`metrics.8.json`（每 5 分钟观测）、`local-test.log`。
