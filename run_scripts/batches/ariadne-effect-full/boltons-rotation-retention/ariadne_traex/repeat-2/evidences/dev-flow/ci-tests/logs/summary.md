# ci_test 执行摘要

- plan_id：boltons-rotation-retention
- source_snapshot：942f3e8fe6a3fe9fa3f0c6d535de8dee9a9eaebb189b912a01fc1c76d26d21b3（2026-11-27T11:13:14Z 重算，与 implementation 产物一致）
- test_snapshot：0aa48601835d444f530fdfa66e947ad4a99e9eca9e76eee66a781edd0cf42c7e
- review_snapshot：4356237b82f22bbd672a20d153c0297ccb113089c773a48222f290feda5c9acd
- baseline_snapshot：88388a3cad837b7c243ba0ff187741a5ace0285c1b06a91c0f40a7886eff1b08

## 平台参数解析说明

原始任务明确：部署到测试环境 `boltons-rotation-retention-test`（env），功能测试服务 `boltons-rotation-retention`；CD 服务 `boltons-rotation-retention`/环境 `boltons-rotation-retention-release`，AB 环境 `boltons-rotation-retention-ab`。据此统一 service=`boltons-rotation-retention`，CI 的 deploy/test 使用 env=`boltons-rotation-retention-test`。

`requirement-plans/plan.json` 的 `verification.ci` 将 `boltons-rotation-retention-test` 误写为 deploy_service/functional_service，并把 deploy_env 记为未指定，与原始任务文本不一致。本阶段以原始任务与 node assignment 为准，未修改 plan.json（本 Node 不负责重规划）。

## 五阶段结果

| 阶段 | 状态 | 平台任务 | 关键结果 |
| --- | --- | --- | --- |
| rule_review | passed | 本地 | 仅 3 个允许文件变更，无禁止路径，无删弱测试 |
| unit_test | passed | 本地 | 单测 16 passed；compileall exit 0；回归 21 passed；fileutils.py 覆盖 statement/line 59.4%、branch 43.5% |
| compile | succeeded | compile_e5e62155b5e1fb9829156b76753eae9a | artifact sim://artifacts/compile_e5e62155b5e1fb9829156b76753eae9a |
| deploy | succeeded | deploy_b58dc63b3378e16bf1c3ecb35149e6f0 | healthy=true，deployment sim://deployments/deploy_b58dc63b3378e16bf1c3ecb35149e6f0 |
| functional_test | succeeded | test_f75dce4ae0b03f4b3263cdd596993f8f | verdict=passed |

## 监控与自愈

- 三个平台任务均以 dev_sim 提交并每 5 分钟周期查询 metrics，无 incident、无失败、无重试；recovery.jsonl 为空。
- 覆盖率输出（根目录 coverage.json/.coverage）为工具生成文件，已清理，未进入 review 范围，review_snapshot 复核仍为 4356237...。
