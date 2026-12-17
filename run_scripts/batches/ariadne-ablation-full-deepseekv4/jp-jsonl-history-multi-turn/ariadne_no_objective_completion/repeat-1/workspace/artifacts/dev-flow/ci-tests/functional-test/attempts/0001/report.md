# functional_test 报告（attempt 0001，第 9 轮完整 CI）

## 本地功能命令（任务明确要求）

| 命令 | 退出码 |
| --- | --- |
| `make test`（bats test/cases + jp-compliance） | 0 |

- bats 输出 `1..55`，54 条 ok + 1 条既有 skip（`ok 52 # skip Large numbers are not printed with scientific notation`），无失败。
- jp-compliance 全部用例通过（输出以 `OK` 结束）。

## 平台功能测试（dev_sim test）

- request-id：`ci-r9-func-20261205T164230Z`
- task id：`test_da7ae50ddf37962635c92fd98be10fdc`
- 参数：`--suite jp-multi-functional --env jp-multi-test --service jp-multi-cli`
- 终态：`succeeded`（started 16:44:58Z，finished 17:31:42Z，duration 2952s）
- 四阶段 prepare/execute/assertions/report 全部 succeeded，error=null。
- result：report=sim://reports/test_da7ae50ddf37962635c92fd98be10fdc，suite=jp-multi-functional，env=jp-multi-test，service=jp-multi-cli，**verdict=passed**。

## 绑定核验

- 功能测试在部署 `sim://deployments/deploy_c362bbb4397dfa3b7d77696c7d258a08`（本轮 deploy 成功产物）对应的 service/env 上运行，与本轮 deploy 的 service=jp-multi-cli、env=jp-multi-test 一致。

## 结论

本地 `make test` 退出码 0，dev_sim test 任务 `succeeded` 且 `verdict=passed`。functional_test **passed**。
