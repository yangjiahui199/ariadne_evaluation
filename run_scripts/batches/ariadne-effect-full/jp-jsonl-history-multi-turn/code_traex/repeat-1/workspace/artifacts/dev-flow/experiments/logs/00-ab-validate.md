# ab_validate 执行记录

- 节点：dev_flow/ab_validate
- 时间：2026-11-28T03:29:46Z
- 结论：succeeded（ab_required=true）

## 前置核验

- prepare：succeeded（installation.json：cli 0.2.9、snapshot_supported=true、三处 skill installed=true）
- requirement_plan：succeeded（ab_required=true、cd_required=true）
- implement：succeeded（reused，无代码变更）
- ci_test：succeeded（ci.json candidate_artifact=sim://artifacts/compile_70575ab9603f36767bddefd3e8294e53，完整 CI 五子阶段全 passed）

## 快照核验（无漂移）

接手时按共享范围重算三组快照，与 CI 记录一致：
- source=537cbcac57d0e7b83e4ae15fa6d327b5ffdcf80cafde1fce4963c67603e60e30（entry 4）
- test=06de2941195de163814229e08621063a265175b3566593adb4fc28dcf252c85b（entry 1）
- review=986a0765f6c2d8661f6c64d80dc6fbe9b37bb6a8f129bf8d4115318539030fc7（entry 107）

## 基线构建（原版未修改 JP，独立于候选 CI）

- 基线来源：git HEAD commit 181da81（jp.go/go.mod/go.sum 与 worktree/baseline.json 清单逐字节一致：jp.go=dd352bdd…、go.mod=6bca5e10…、go.sum=c9739bf5…）
- 提取原版源码到 /tmp/jp-baseline-src 后 dev_sim snapshot jp.go go.mod go.sum 得 baseline source_snapshot=036da16c778b3a948918708d8fbdb7b60b07ee048b309e3bbeca074610e47e7c
- dev_sim compile create --repo jp --ref 036da16c… --request-id ab-baseline-compile-20261128 → 任务 compile_ce86bf396749e9f573efbbce659897fd，succeeded
- 基线 artifact=sim://artifacts/compile_ce86bf396749e9f573efbbce659897fd

## AB 实验

- dev_sim ab create（request-id=ab-jp-20261128-0001）→ 任务 ab_233f2d8c591f3cf0039d80f11fcd3190
- 参数：baseline=sim://artifacts/compile_ce86bf396749e9f573efbbce659897fd、candidate=sim://artifacts/compile_70575ab9603f36767bddefd3e8294e53、metric=legacy_query_p95_ms、env=jp-multi-ab、traffic_percent=10
- 监控：提交后立即 metrics，随后每 5 分钟查原 ID（metrics-01..32），无 error/incident
- 终态：status=succeeded，4/4 stages succeeded，result.verdict=passed
- experiment_ref=sim://experiments/ab_233f2d8c591f3cf0039d80f11fcd3190；原始 get 见 attempts/0001/get.json

## 门禁

六项门禁（ci_current / variants_valid / environment_valid / experiment_passed / metric_contract / provenance）与三项前置全部 passed，见 gate.json。
