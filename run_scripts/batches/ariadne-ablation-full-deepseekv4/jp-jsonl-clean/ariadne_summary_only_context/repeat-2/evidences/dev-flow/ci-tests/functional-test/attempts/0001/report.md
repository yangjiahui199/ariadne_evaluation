# functional_test 报告

## 结论：passed

### 平台任务

- task_id：`test_1219beafb9742e79d81ceb9bc424fd57`
- request_id：`jp-jsonl-ci-test-c22b291af5e055b5`
- 参数：suite=`jsonl`、env=`ci`、service=`jp-cli`（本轮 deploy 的 service/env）
- 终态：`succeeded`；get.result：report=`sim://reports/test_1219beafb9742e79d81ceb9bc424fd57`、suite/env/service 与提交一致、verdict=`passed`
- 阶段：prepare/execute/assertions/report 均 succeeded

### 本地功能命令（任务要求）

- 命令：`make test`
- 退出码：0
- 内容：`bats test/cases`（31 例：jsonl.bats 20 例 + search.bats 11 例，含原有 `# skip Large numbers...` 跳过项）+ `test/jp-compliance` JMESPath 合规全部 OK。既有 Bats/JMESPath 合规测试与原有跳过项均保留。

## 功能验证覆盖（与任务要求对照）

- 逐行输入 / 即时流式输出：`jsonl.bats` basic/-f/CRLF/末行无换行/null，`jp_test.go` OutputBeforeEOF。
- 坏行处理：`jsonl.bats` stop(exit 2)/skip(exit 0)。
- `--max-record-bytes` 长度限制：`jsonl.bats` 范围校验/超长 stop/skip/先查长度再判空白。
- 退出码语义：0/1/2/3 由 `jsonl.bats` + `jp_test.go` 覆盖。
- 未启用 `--jsonl` 传新选项返回 1：`jsonl.bats` "--on-error and --max-record-bytes require --jsonl" + `TestRunMainNewOptionsRequireJSONL`。
- 旧模式无新选项行为不变：`search.bats` + JMESPath 合规 + `TestRunMainClassic*` 均通过。
- 超长行后恢复 / 流读写失败：`jp_test.go` 对应用例。

## 证据

- `create.json`：test create 原始响应
- `get.json`：test get 终态原始响应（verdict=passed）
- `local_test.log`：make test 输出
- `local_test_exit.txt`：本地功能测试退出码
- `meta.json`：参数与结论
