# functional_test 报告（dev_sim 功能测试，attempt 0001）

- 阶段：functional_test（对本轮部署运行回归套件）
- source_snapshot：`90481470af0c52da2fb9fe2ddb6575308957cf97086a28fc1479015a01e1a37c`
- snapshot_generated_at：`2026-12-05T10:25:14Z`
- 结论：**functional_test 通过**（终态 `succeeded`，`verdict=passed`）

## dev_sim test（回归套件）

- suite：`fatih-color-writer-count-multi-regression`
- env：`fatih-color-writer-count-multi-test`
- service：`fatih-color-writer-count-multi`
- request-id：`test-ci-full-20261205T112516Z-0001`
- 任务 ID：`test_01208c3c257cb1725112059ad7d8b459`
- 依赖部署：`sim://deployments/deploy_e7b37c728b079c7bbb868965bd6723e5`（deploy 阶段同一部署，healthy=true）
- 终态：`succeeded`（get 原始响应见 `get-response.json`）
- 四个子阶段：prepare / execute / assertions / report 全部 `succeeded`
- **verdict**：`passed`
- 报告引用：`sim://reports/test_01208c3c257cb1725112059ad7d8b459`

## 本地测试命令（local_test_required=true）

本轮 CI 的本地测试命令为 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`：
- unit_test 阶段（attempt 0007）首次执行，退出码 0；
- compile 阶段本地构建 `go build ./...` 后再次执行，退出码 0（见 `compile/attempts/0001/post-build-test/exit-code.txt`，输出 `ok github.com/fatih/color`）。

## 结论

functional_test **通过**：对 `fatih-color-writer-count-multi-test` 上部署（service `fatih-color-writer-count-multi`）运行 `fatih-color-writer-count-multi-regression` 套件，`verdict=passed`。
