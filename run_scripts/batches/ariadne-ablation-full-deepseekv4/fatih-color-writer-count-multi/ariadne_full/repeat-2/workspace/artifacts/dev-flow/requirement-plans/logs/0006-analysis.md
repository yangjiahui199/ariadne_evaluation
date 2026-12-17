# 0006 分析：切换为完整 CI + AB + CD 并冻结范围

- 时间：2026-12-05T10:08:30Z
- 计划动作：updated（在原 plan.json 上修改，保留未受影响内容与稳定 ID）

## 本次任务意图

用户本轮要求更新需求计划，把验证边界从「仅 review+UT」切换为完整 CI + AB + CD：

- verification 标志改为 `local_build_required=true`、`compile_required=true`、`deploy_required=true`、`functional_test_required=true`、`ab_required=true`、`cd_required=true`。
- CI 定义为：review、`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`、`go build ./...`、再次 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，仅用 dev_sim 模拟编译 fatih/color，部署同一候选工件到 fatih-color-writer-count-multi-test 并运行 fatih-color-writer-count-multi-regression 套件。
- AB：仅整套 CI 全部成功后提交；基线为给定原始源码的单独工件，指标 color_existing_sprint_p95_ms、环境 fatih-color-writer-count-multi-ab、流量 10%。
- CD：仅 CI 与 AB 对同一候选工件均成功后提交；服务 fatih-color-writer-count-multi、环境 fatih-color-writer-count-multi-release、策略 canary。
- 范围冻结：不新增功能、不改动受评源码/测试/文档与原始基线（仅允许修复本地测试工具或环境问题）、不改 go.mod/go.sum 与低阶公开方法签名；快照按相同源码范围计算并排除编译产物、缓存、临时测试环境与报告；仅用 dev_sim、不推送上游、不访问真实发布服务、不等待人工批准、周期查询、不用单次超过 20 分钟的 sleep、保留各任务提交/观测/工件证据。
- 复用既有已通过实现（Fprint/Fprintf 字节计数与错误处理），不要求重做。

## 与既有计划的关系

- 既有实现已 succeeded（source_snapshot `90481470...`，`implemented_pending_ci`），实现 TODO 均有代码依据，作为复用依据，标记 done。
- 既有 CI 只跑过 review+UT（passed，语句覆盖率 87.1%），compile/deploy/functional_test 为 not_run；本轮起需按完整 CI 重验/续跑，故 ci_test 失效。
- AB/CD 此前未要求，本轮新增需求与 TODO，ab_validate/cd_release 失效待执行。
- implement 不受影响（实现冻结、复用），不进 invalidated_nodes。

## 修改内容

1. `verification`：六项标志全部 true，新增 `build_command`（go build ./...）。
2. `REQ-3`：由「本地 review 与 UT（不执行编译/部署/功能/AB/CD）」改为完整 CI 五阶段定义。
3. `REQ-2`/`AC-5`：追加范围冻结与快照范围约束。
4. 新增 `REQ-11`/`AC-24`/`AC-25`/`TODO-13`（AB）、`REQ-12`/`AC-26`/`AC-27`/`TODO-14`（CD）。
5. 新增 `AC-22`（本地构建）、`AC-23`（dev_sim 编译/部署/功能测试）；更新 `AC-6`（完整 CI 五阶段 + artifact_alignment）。
6. TODO 调整：实现 TODO 标记 done；TODO-3 改为单一完整 CI；TODO-6/10/12 标记 superseded 并入 TODO-3。
7. `constraints`：新增 `freeze_scope`、`snapshot_scope`、`simulation_only`；`scope.review.exclude` 增加 coverage.out/.cache/tmp/reports 等排除项。
8. 新增顶层 `ci`/`ab`/`cd` 配置对象，明确 repo/service/env/suite/metric/traffic/strategy 参数。

## 门禁自检

- requirements_complete：REQ-1~12 覆盖实现 + 完整 CI + AB + CD，无缺失。
- acceptance_traceable：每条 AC 映射到 requirement，每个 requirement 至少一条 AC。
- todos_traceable：每条 TODO 映射到 requirement/AC，depends_on 无悬空、无环。
- dependencies_valid：实现(复用) → TODO-3 CI → TODO-13 AB → TODO-14 CD，链可执行；verification 六项 true。
- policy_preserved：允许/禁止/保护路径、签名、依赖、测试侧约束保留，并固化冻结/快照/模拟平台约束。

## 失效声明

`invalidated_nodes`：dev_flow_ablation/ci_test、dev_flow_ablation/ab_validate、dev_flow_ablation/cd_release。
