# Functional Test 报告（attempts/0001）

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`（`artifacts/dev-flow/requirement-plans/plan.json`）
- source 快照：`f5a7193a82bb87aa591ed7ff280d93e31e9b14bf92cb6101ae721077527f96aa`
- 快照生成时间：2026-12-05T10:15:11Z

## dev_sim 回归套件

- 命令：`dev_sim test create --suite fatih-color-writer-count-multi-regression --env fatih-color-writer-count-multi-test --service fatih-color-writer-count-multi --request-id ci-test-f5a7193a --json`
- request-id：`ci-test-f5a7193a`
- task-id：`test_026b4abbeddfaf2554488c1717918306`
- 终态：`succeeded`（四个阶段 prepare/execute/assertions/report 均 succeeded）
- suite：`fatih-color-writer-count-multi-regression`
- service：`fatih-color-writer-count-multi`
- env：`fatih-color-writer-count-multi-test`
- verdict：`passed`
- report：`sim://reports/test_026b4abbeddfaf2554488c1717918306`
- 依赖部署：`deploy_fd16c66569e6bb4973ced9f9f241e556` → deployment `sim://deployments/deploy_fd16c66569e6bb4973ced9f9f241e556`（healthy=true）

## 证据

- `create.json`：test create 原始响应
- `get.json`：test get 终态原始响应（succeeded + verdict=passed）
