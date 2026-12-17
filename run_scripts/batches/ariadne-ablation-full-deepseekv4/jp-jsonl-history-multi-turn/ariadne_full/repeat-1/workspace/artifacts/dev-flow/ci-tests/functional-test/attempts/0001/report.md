# functional_test 报告（attempt 0001）

- 阶段：functional_test
- 结论：passed
- task ID：`test_3a853eac6961315683d07ac521292a82`
- request-id：`ci-test-26a91cb8-0001`
- source 快照：`26a91cb8973429fced9fbe55f4079e2538ff23f1ee94bb1ce33e571253652929`
- 检查时间：2026-12-05T19:08:30Z

## 1. 提交参数

```bash
dev_sim test create \
  --suite jp-multi-functional \
  --env jp-multi-test \
  --service jp-multi-cli \
  --request-id ci-test-26a91cb8-0001 --json
```

- `--suite` 为任务要求的 `jp-multi-functional`，`--env` 为 `jp-multi-test`，
  `--service` 为 `jp-multi-cli`，与上一阶段部署（deploy_9cad4a5c9dae7e0e22156295c7ae0e83）
  的服务/环境一致。

创建返回：`status=queued`，`estimated_finish_at=2026-12-05T19:07:58.402Z`，
`duration_seconds=2106`，`reused=false`。

## 2. 监控与终态

- 提交后立即单次 `metrics`，随后每 5 分钟查询一次（metrics_0002..metrics_0007），共 7 次观测。
- 全程 `error_count=0`、`failed_stage_count=0`、`incident=null`，无严重故障。
- 最终 `status`：`succeeded`。

`get` 终态：

- `status`: succeeded
- `started_at`: 2026-12-05T18:34:37.702Z
- `finished_at`: 2026-12-05T19:07:58.402Z
- 四个子阶段 prepare/execute/assertions/report 全部 succeeded
- `result.report`: `sim://reports/test_3a853eac6961315683d07ac521292a82`
- `result.suite`: `jp-multi-functional`
- `result.env`: `jp-multi-test`
- `result.service`: `jp-multi-cli`
- `result.verdict`: `passed`

## 3. 本地功能命令证据（make test）

`make test` 已于本轮 unit_test 阶段真实执行，退出码 0：bats 11 项（10 通过 + 1 skip）+
JMESPath compliance 全通过（旧模式回归）。见 unit-test/attempts/0008/make_test_stdout.txt
（exit 0）与 unit-test/attempts/0008/report.md。

## 4. 绑定核验

- 套件/环境/服务与提交参数一致（jp-multi-functional / jp-multi-test / jp-multi-cli）✅
- 对应部署 deploy_9cad4a5c9dae7e0e22156295c7ae0e83（jp-multi-test 就绪后）✅
- `verdict=passed`（各任务成功）✅
- 本地 `make test` 退出码 0 ✅

## 5. 结论

在 jp-multi-test 就绪部署上运行 jp-multi-functional 套件（服务 jp-multi-cli）取得
`verdict=passed`，各任务全部成功，原始报告 `sim://reports/test_3a853eac6961315683d07ac521292a82`
已保存；本地 `make test` 退出码 0。functional_test 阶段通过。
