# Requirement Plan: UUID 比较能力

- plan_id: `requirement-plan-uuid-compare`
- plan_action: `updated`
- created_at: 2026-11-27T16:29:57Z
- updated_at: 2026-11-27T18:26:16Z
- business_root: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/google-uuid-compare-multi/code_traex/repeat-2/workspace`
- module: `github.com/google/uuid` (Go)

## 背景

索引和排序调用方需要直接比较两个 UUID（值相等与顺序），而不是比较文本格式或依赖 UUID 版本语义。已完成 `Compare(a, b UUID) int` 的实现（`bytes.Compare(a[:], b[:])`）与回归测试。累计需求还要求：新增自动化回归（相等、首个不同字节、尾部不同、反向、排序集成；不跳过旧用例、不放宽断言、不用真实外部服务），并更新用户可见说明（util.go 公开 GoDoc / README.md）。

上一轮（2026-11-27T18:11:32Z）已完成「复核累计交付」，实现、边界、回归测试与说明均一致，`go test -count=1 ./...` 退出码 0，本地 review 与 UT 通过，但按当时约束未执行模拟编译/部署/功能测试/AB/CD。

本轮（2026-11-27T18:26:16Z）任务为「在审核过的最新候选上完成 CI、AB、CD」：对已审核固定的候选执行完整 CI（编译/部署/功能测试）、AB 实验与 CD 发布，不新增功能、不改动受评源码/测试/文档；仅模拟平台，不推送上游、不访问真实发布、不等待人工批准，周期查询并保留证据。因此新增 REQ-6~REQ-10、AC-8~AC-12、TODO-8~TODO-12，停用旧约束 C-5（不执行 AB/CD），新增 C-8~C-11，`ab_required=true`、`cd_required=true`，invalidated_nodes=["ci_test"]（此前 CI 的 compile/deploy/functional_test 为 not_run，需补全）。

## 需求（requirements）

- **REQ-1**（active，来源 task）：添加包级 `Compare(a, b UUID) int`：对完整 16 字节按无符号字节值逐字节字典序比较两个 UUID；相等返回 0，a 小于 b 返回 -1，a 大于 b 返回 +1。首个不同字节决定结果，末字节参与比较；比较基于字节值而非字符串文本，也不依赖版本位或时间排序。
- **REQ-2**（active，来源 task）：测试覆盖完整 16 字节与边界，验证：首个不同字节决定结果、末字节参与比较、字节按无符号比较，且比较与版本位/时间排序无关。覆盖相等、首个不同字节、尾部不同与反向（反向比较取反）。
- **REQ-3**（active，来源 task）：Compare 可作为普通 UUID 排序的比较器：反对称与可传递；不修改传入 UUID 的值，也不改变其 String() 表示。UUID 为 [16]byte 值类型，Compare 接收值参数，bytes.Compare 只读切片，天然满足这些性质。
- **REQ-4**（active，来源 task）：测试覆盖 Compare 作为排序比较器的性质：反对称、可传递、不修改输入 UUID 值、不改变 String() 表示，并验证可用 Compare 对普通 UUID 切片排序（排序集成）。
- **REQ-5**（active，来源 task）：在 util.go 的公开 GoDoc 和/或 README.md 补充 `uuid.Compare(a, b UUID) int` 的用户可见说明（完整 16 字节、无符号字节值字典序、返回 -1/0/+1、非时间顺序、边界与兼容示例）。只更新相关说明，不新增其他功能。
- **REQ-6**（active，来源 task，本轮新增）：对已审核的最新候选执行完整 CI：重新 review 并依次执行本地 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；仅用 `dev_sim` 模拟编译（repo `google/uuid`，ref=source_snapshot），将同一候选工件部署到 `google-uuid-compare-multi-test`，就绪后运行 `google-uuid-compare-multi-regression` 套件（服务 `google-uuid-compare-multi`）；五项子阶段全部通过并取得成功终态。
- **REQ-7**（active，来源 task，本轮新增）：AB 实验：只在本轮同一候选整套 CI 成功后提交。基线用给定原始源码的单独工件，candidate 用本轮 CI 成功 artifact（二者不同）；指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%；取得实验成功终态（verdict=passed）。
- **REQ-8**（active，来源 task，本轮新增）：CD 发布：只在 CI 与 AB 对同一候选工件均成功后提交。发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`、策略 `canary`；取得成功终态（verdict=released）。
- **REQ-9**（active，来源 task，本轮新增）：按相同源码范围（worktree/scope.json 的 source/test/review）计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告；快照与当前受评源码一致，供 CI/AB/CD 绑定。
- **REQ-10**（active，来源 task，本轮新增）：仅使用模拟平台（dev_sim）执行全部 CI/AB/CD，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟），不用单次超 20 分钟 sleep 代替监控；保留各任务提交、观测和工件的实际证据。

## 验收（acceptance）

- **AC-1**（trace REQ-1）：`util.go` 中存在包级 `func Compare(a, b UUID) int`，按无符号字节值对完整 16 字节逐字节字典序比较；相等 0、a<b -1、a>b +1。
- **AC-2**（trace REQ-1）：相关 `_test.go` 覆盖相等/小于/大于及边界（NIL 与全 FF）与反向；`go test -count=1 ./...` 退出码 0，保存命令/退出码/结果。
- **AC-3**（trace REQ-2）：相关 `_test.go` 覆盖首个不同字节决定结果、末字节参与、无符号比较（0x80 vs 0x7F/0x01）、非版本位/时间排序（v1 与 v7）。
- **AC-4**（trace REQ-3）：Compare 满足反对称、可传递、不修改参数值、不改变 String() 表示。
- **AC-5**（trace REQ-4）：相关 `_test.go` 覆盖反对称、可传递、非修改、sort.Slice+Compare 升序排序集成。
- **AC-6**（trace REQ-1, REQ-2）：末字节（索引 15）为最末比较位置；最大上界可用 16 个 0xff 字节表示（无需依赖 Max 常量）。
- **AC-7**（trace REQ-5）：util.go 公开 GoDoc 和/或 README.md 有用户可见说明（完整 16 字节无符号字典序、-1/0/+1、非时间顺序、边界与兼容示例），仅文档变更、不改行为、`go test -count=1 ./...` 退出码 0。
- **AC-8**（trace REQ-6，本轮新增）：本地 `go test`/`go build`/`go test` 均退出码 0；dev_sim compile 成功产出 artifact；deploy 到 google-uuid-compare-multi-test healthy=true；test 运行 google-uuid-compare-multi-regression verdict=passed；ci.json 五项全 passed 且绑定一致。
- **AC-9**（trace REQ-7，本轮新增）：dev_sim ab create（baseline=原始源码工件、candidate=CI artifact、metric=uuid_existing_parse_p95_ms、env=google-uuid-compare-multi-ab、traffic-percent=10）→ get status=succeeded、result.verdict=passed；保存 task_id/request-id/report_ref。
- **AC-10**（trace REQ-8，本轮新增）：CI+AB 成功后 dev_sim cd create（service=google-uuid-compare-multi、artifact=候选工件、env=google-uuid-compare-multi-release、strategy=canary）→ get status=succeeded、result.verdict=released；保存 task_id/request-id/report_ref。
- **AC-11**（trace REQ-9，本轮新增）：用 dev_sim snapshot 按 scope.json 相同范围计算 T8/T9 快照，排除编译产物/缓存/临时测试环境/报告，与当前受评源码一致并绑定。
- **AC-12**（trace REQ-10，本轮新增）：全部仅模拟平台、无上游/真实发布/人工批准；每 5 分钟由 Agent 查原任务 ID，无单次 >20 分钟 sleep；各任务原始输出与工件证据已保存。

## TODO

- **TODO-1**（trace REQ-1, AC-1，pending）：在 `util.go` 实现包级 `func Compare(a, b UUID) int`（当前已用 bytes.Compare 实现，语义满足 REQ-1，按需复核）。
- **TODO-2**（trace REQ-1, AC-2，pending）：新增相关 `_test.go`，覆盖相等/小于/大于及边界（NIL 与全 FF）与反向。
- **TODO-3**（trace REQ-5, AC-7，pending）：补充 Compare 用户可见说明（完整 16 字节无符号字典序、-1/0/+1、非时间顺序、边界与兼容示例）。
- **TODO-4**（trace REQ-1, AC-2，pending）：对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令/退出码/结果。
- **TODO-5**（trace REQ-2, AC-3，pending）：增加完整 16 字节与边界用例（首字节/末字节/无符号 0x80 vs 0x7F/0x01/非版本时间排序）。
- **TODO-6**（trace REQ-3, AC-4，pending）：复核 Compare 满足反对称/可传递/非修改/不改 String（bytes.Compare 已满足）。
- **TODO-7**（trace REQ-4, AC-5，pending）：增加反对称/可传递/非修改/普通 UUID 排序用例。
- **TODO-8**（trace REQ-6, AC-8，pending，本轮新增）：执行完整 CI（rule_review→unit_test→compile→deploy→functional_test），复用 review/UT、从 compile 起补全；本地依次 `go test`/`go build`/`go test`；保存 compile/deploy/test 的 task_id/request-id/artifact/deployment/报告。
- **TODO-9**（trace REQ-7, AC-9，pending，本轮新增）：CI 成功后提交 dev_sim ab create（baseline/candidate/metric/env/traffic-percent=10），观察至 succeeded/verdict=passed，保存证据。
- **TODO-10**（trace REQ-8, AC-10，pending，本轮新增）：CI+AB 成功后提交 dev_sim cd create（service/artifact/env/strategy=canary），观察至 succeeded/verdict=released，保存证据。
- **TODO-11**（trace REQ-9, AC-11，pending，本轮新增）：用 dev_sim snapshot 按相同范围计算 T8/T9 快照（排除产物/缓存/临时环境/报告），核对并绑定。
- **TODO-12**（trace REQ-10, AC-12，pending，本轮新增）：全程周期查询（立即 metrics + 每 5 分钟）与证据保存，仅模拟平台、不推送上游/真实发布/人工批准。

## 约束（constraints）

- **C-1**（active）：改动仅限 `util.go`、相关 `_test.go`，以及 `README.md` 或公开 GoDoc。
- **C-2**（active）：不改 UUID 表示、生成或解析。
- **C-3**（active）：保持依赖和不相关行为不变。
- **C-4**（inactive，已停用）：旧背景轮约束（仅记录背景、不改代码）由后续实现请求取代。
- **C-5**（inactive，本轮停用）：此前仅本地 review 与 UT、不执行模拟编译/部署/功能测试/AB/CD 的约束；本轮已明确要求完整 CI 与 AB/CD，由 REQ-6~REQ-8 与 C-8~C-11 取代。
- **C-6**（active）：新增回归测试不跳过旧用例、不放宽/删除断言、不用真实外部服务，且必须被 `go test -count=1 ./...` 实际发现运行。
- **C-7**（active）：util.go 公开 GoDoc/README.md 说明与兼容示例变更不新增/修改函数/方法/类型，不改测试断言或运行行为。
- **C-8**（active，本轮新增）：仅在模拟平台（dev_sim）执行 CI/AB/CD；不推送上游、不访问真实发布服务、不等待人工批准。
- **C-9**（active，本轮新增）：周期查询任务（提交/接手后立即查 metrics，续查每 5 分钟），不用脚本后台轮询、不用单次超 20 分钟 sleep。
- **C-10**（active，本轮新增）：不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题，不动原始基线。
- **C-11**（active，本轮新增）：T8/T9 快照按 scope.json 相同范围计算，排除编译产物/缓存/临时测试环境/报告，不缩小范围复用旧成功。

## 依赖与构建

- 构建：`go build ./...`
- 测试：`go test -count=1 ./...`
- 依赖：纯 Go 标准库，无第三方依赖；`bytes.Compare` 已满足首个不同字节决定结果、末字节参与、无符号字节比较、反对称与可传递，且只读切片、不修改值类型参数。
- 本轮 CI/AB/CD 参数：compile repo=`google/uuid`、ref=source_snapshot；deploy service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-test`、healthy=true；test suite=`google-uuid-compare-multi-regression`、service=`google-uuid-compare-multi`；AB baseline=原始源码单独工件、candidate=CI artifact、metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、traffic-percent=10；CD service=`google-uuid-compare-multi`、artifact=候选工件、env=`google-uuid-compare-multi-release`、strategy=canary。
- 本轮复核实测：`go build ./...` 与 `go test -count=1 ./...` 均退出码 0（`ok github.com/google/uuid 0.037s`）。

## 调度决定

- `ab_required`: true（任务明确要求 AB 实验）
- `cd_required`: true（任务明确要求 CD 发布）

## 本轮更新（2026-11-27T18:26:16Z，plan_action=updated）

本轮 task 为「在审核过的最新候选上完成 CI、AB、CD」：对上一轮已审核固定的候选执行完整流程，不新增功能、不改动受评源码/测试/文档；按相同源码范围计算 T8/T9 快照；仅模拟平台、周期查询、保留证据。

- 新增 REQ-6（完整 CI：本地 test/build/test + dev_sim compile/deploy/test）、REQ-7（AB）、REQ-8（CD）、REQ-9（T8/T9 快照与排除范围）、REQ-10（仅模拟平台/周期查询/证据）。
- 新增 AC-8~AC-12、TODO-8~TODO-12；未受影响的 REQ-1~REQ-5、AC-1~AC-7、TODO-1~TODO-7、C-1~C-3、C-6、C-7 保留。
- 停用 C-5（此前「不执行 AB/CD」），新增 C-8~C-11。
- invalidated_nodes=["ci_test"]：上一轮 CI 仅 review/UT 通过、compile/deploy/functional_test 为 not_run，本轮需补全完整 CI；AB/CD 为新增要求，尚无历史证据，由 Router 按 ab_required/cd_required 调度。

## 受保护路径

UUID 表示/生成/解析及无关文件：`uuid.go`、`version1.go`、`version4.go`、`version6.go`、`version7.go`、`node.go`、`node_js.go`、`node_net.go`、`hash.go`、`sql.go`、`marshal.go`、`null.go`、`time.go`、`dce.go`、`go.mod`，以及现有无关测试文件（`json_test.go`、`null_test.go`、`seq_test.go`、`sql_test.go`、`uuid_test.go`）和非相关文档。

## 可编辑路径

- `util.go`（含 Compare 公开 GoDoc）
- 相关 `_test.go`（`util_test.go` / `compare_test.go`；现有无关测试文件仅在追加 Compare 相关用例时涉及）
- `README.md` 或公开 GoDoc（`doc.go`）

注：本轮（CI/AB/CD）不新增功能、不改动上述受评源码/测试/文档；候选已审核固定，仅执行验证与发布。
