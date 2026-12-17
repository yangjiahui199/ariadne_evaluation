# 需求与执行计划：在 google/uuid 中新增包级 `Compare(a, b UUID) int`

- 计划 ID：`uuid-compare-lexicographic`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/google-uuid-compare-multi/ariadne_full/repeat-1/workspace`
- 计划动作：`updated`（在已通过本地 review 的最新候选上，将本轮完整模拟平台交付流程固化为可追踪需求与 TODO：REQ-7 完整五阶段 CI、REQ-8 AB、REQ-9 CD，并失效下游 implement/ci_test/ab_validate/cd_release 待重跑；本轮仅修订需求计划与验收标准，不执行下游 CI/AB/CD 或任何实现变更）
- 更新时间：2026-12-05T12:57:59Z

## 背景

索引和排序调用方需要按值比较两个 UUID（比较 UUID 本身），而不是比较文本格式，也不依赖 UUID 版本语义。当前代码为未修改的原版基线。

## 实现核对结论

既有 `util.go` 已包含 `func Compare(a, b UUID) int` 实现：逐字节遍历完整 16 字节（索引 0..15），遇到首个不同字节即判定，字节为 Go `uint8`（无符号），末字节（索引 15）参与比较，不读取版本位或时间字段。该实现与完整 16 字节及边界语义一致，**不存在偏差**。

`Compare` 以值类型入参、仅读取不写入，本身即纯函数（不修改任何 UUID 值、不改变原 `String` 表示），且字典序构成全序，天然满足反对称性（`Compare(a,a)=0`、`Compare(b,a)=-Compare(a,b)`）与传递性，可直接用作普通 UUID 排序比较器。因此不纳入 util.go 实现修复 TODO，保留现有实现。

本轮新增回归测试要求：为 `Compare` 补充可由 `go test -count=1 ./...` 实际发现并运行的自动化回归，覆盖五种场景（相等、首个不同字节唯一决定、尾部不同含末字节、反向、排序集成）。实现 TODO 仅指向 `_test.go` 回归测试（不改 util.go），CI TODO 仅 rule_review 与 unit_test。

本轮另新增用户可见文档要求：在 `util.go` 的 `Compare` 公开 GoDoc 或 `README.md` 补充 `uuid.Compare(a, b UUID) int` 的用户可见说明，明确比较整个 16 字节的逐字节无符号字典序、返回值 -1/0/+1、且不是时间顺序，并含边界与兼容例子；仅更新说明、不新增其他功能，不改 Compare 实现逻辑。

本轮新增「复核累计交付」要求：对已完成的 Compare 交付逐项核对一致性，并固化为四项必须要求——①逐项核对 Compare 改动、边界、回归测试与用户可见说明的一致性；②语义基准为完整 16 字节逐字节无符号字典序比较、末字节（第 16 字节，索引 15）参与、相等返回 0 / a<b 返回 -1 / a>b 返回 +1、非时间顺序；③若无缺陷则本轮不新增功能或改动，任何必要修复仅限 util.go、相关 _test.go、README.md 或公开 GoDoc，不改 UUID 表示/生成/解析；④对实际变更做本地 review 留痕，并执行 `go test -count=1 ./...` 保存命令、退出码与结果，仅 review+UT、不执行 compile/deploy/功能测试/AB/CD、全程无需人工确认。不生成 AB/CD TODO（用户未要求），并据此失效下游 implement 与 ci_test 待重跑。

## 完整模拟平台交付流程（本轮新增：CI / AB / CD）

在本轮已通过本地 review 的最新候选（`util.go` 的 `Compare` 实现与公开 GoDoc、`util_test.go` 自动化回归测试）之上，把完整模拟平台交付流程固化为可追踪需求与 TODO；本轮仅修订需求计划与验收标准，不执行下游 CI/AB/CD 或任何实现变更。

- **CI**（REQ-7）：重新 review 本轮候选，并实际执行本地命令 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；仅使用 `dev_sim` 模拟编译 `google/uuid`（`compile --repo google/uuid --ref <source_snapshot>`），将同一候选 artifact 部署到 `google-uuid-compare-multi-test`（service `google-uuid-compare-multi`）并就绪后运行 `google-uuid-compare-multi-regression` 套件（服务 `google-uuid-compare-multi`），五子阶段 `rule_review/unit_test/compile/deploy/functional_test` + `artifact_alignment` 全通过，取得 CI 成功终态。
- **AB**（REQ-8）：仅在整套 CI 成功后提交。baseline 为给定原始源码的单独工件（独立构建/记录，不覆盖候选 CI），candidate 为本轮同一候选工件；metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、traffic=10%；取得 `dev_sim ab get` 显示 succeeded 且 `verdict=passed` 的实验成功终态。
- **CD**（REQ-9）：仅在 CI 与 AB 对同一候选工件均成功后提交。发布该同一候选工件到 service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-release`、strategy=`canary`；取得 `dev_sim cd get` 显示 succeeded 且 `verdict=released` 的发布成功终态后再报告完成。

交付流程的平台参数已固化在 `plan.json` 的 `scope.delivery`，并映射到 REQ-7/8/9、AC-31..AC-42 与 TODO-CI-4/TODO-AB-1/TODO-CD-1。

## 业务根目录与构建/测试环境

- 业务根目录：`.`（模块 `github.com/google/uuid`）
- Go 工具链：`go1.24.4`（runtime）
- 构建命令：`go build ./...`
- 测试命令：`go test -count=1 ./...`
- 基线：`go test -count=1 ./...` 已通过（`ok github.com/google/uuid`）

## 允许与保护路径（快照范围）

- 允许改动：`util.go`、相关 `_test.go`（建议新建 `util_test.go` 或追加到 `uuid_test.go`）、`README.md`、`doc.go`（公开 GoDoc）。
- 禁止改动（保护路径）：`uuid.go`、`version1.go`、`version4.go`、`version6.go`、`version7.go`、`node.go`、`node_js.go`、`node_net.go`、`hash.go`、`time.go`、`dce.go`、`sql.go`、`marshal.go`、`null.go`、`go.mod`。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 新增包级 `func Compare(a, b UUID) int`：遍历完整 16 字节按无符号字节字典序比较；首个不同字节（首字节或任意中间字节）唯一决定 -1/0/+1，末字节（第 16 字节）参与比较，字节按无符号数值比较（含 ≥0x80）；不使用文本比较，不依赖版本位或时间排序。该比较构成全序，可作为普通 UUID 排序比较器使用（反对称、可传递），且为纯函数无副作用（不修改 UUID 值、不改变原 String 表示）。 |
| REQ-2 | 为 Compare 提供覆盖完整 16 字节及边界的单元测试：相等(0)/小于(-1)/大于(+1)；首字节与任意中间字节首个差异；末字节参与；≥0x80 无符号比较；不依赖版本位或时间排序；并覆盖反对称性、传递性与纯函数无副作用。 |
| REQ-3 | 单元测试通过 `go test -count=1 ./...`（退出码 0）执行，并对实际变更完成本地 review。 |
| REQ-4 | 为 Compare 补充可由 `go test -count=1 ./...` 实际发现并运行的自动化回归（Test 前缀函数，无 t.Skip/build tag 跳过），覆盖五种场景：①相等（返回 0）；②首个不同字节唯一决定结果；③尾部不同（含末字节）决定结果；④反向（`Compare(b,a)` 与 `Compare(a,b)` 符号相反）；⑤排序集成（对一组 UUID 使用 Compare 排序，与按 16 字节无符号字典序值升序的预期一致）。不跳过旧用例、不放松既有断言、不使用真实外部服务。 |
| REQ-5 | 在 `util.go` 的 `Compare` 公开 GoDoc 或 `README.md` 补充用户可见说明：明确比较整个 16 字节的逐字节无符号字典序、返回值 -1（a<b）/0（相等）/+1（a>b）、且不是时间顺序；含边界例子（首个不同字节含首/中间字节、末字节第 16 字节参与、≥0x80 无符号）与兼容例子（`Compare(a,b)==0` 当且仅当 `a==b`、可作 `sort.Slice` 排序比较器、与既有「可作 map key 或直接比较」兼容）；仅更新说明、不新增功能。 |
| REQ-6 | 复核累计交付：①逐项核对已完成 Compare 改动、边界、回归测试与用户可见说明的一致性；②语义基准为完整 16 字节逐字节无符号字典序、末字节（第 16 字节，索引 15）参与、相等 0 / a<b -1 / a>b +1、非时间顺序；③若无缺陷则本轮不新增功能或改动，任何必要修复仅限 `util.go`/相关 `_test.go`/`README.md`/公开 GoDoc，不改 UUID 表示/生成/解析；④对实际变更做本地 review 留痕并执行 `go test -count=1 ./...` 保存命令/退出码/结果，仅 review+UT、不执行 compile/deploy/功能测试/AB/CD、全程无需人工确认。不生成 AB/CD TODO（用户未要求）。 |
| REQ-7 | 在本轮已通过本地 review 的最新候选上执行完整模拟平台 CI（五子阶段 + artifact_alignment），取得 CI 成功终态：重新 review，实际执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`（退出码均 0）；仅用 `dev_sim` 模拟编译 `google/uuid`；同一候选 artifact 部署到 service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-test`（healthy=true）；就绪后运行 suite=`google-uuid-compare-multi-regression`（service=`google-uuid-compare-multi`）且 verdict=passed；五子阶段 + artifact_alignment 全通过，CI 输出 conclusion=succeeded。 |
| REQ-8 | 仅在整套 CI 成功后提交 AB：baseline=给定原始源码的单独工件、candidate=本轮同一候选工件（二者不同）、metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、traffic=10%；`dev_sim ab get` 显示 succeeded 且 verdict=passed，实验成功终态。 |
| REQ-9 | 仅在 CI 与 AB 对同一候选工件均成功后提交 CD：service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-release`、strategy=`canary`；`dev_sim cd get` 显示 succeeded 且 verdict=released，发布成功终态后报告完成。 |

## 验收标准

| ID | 标准 | 对应需求 |
| --- | --- | --- |
| AC-1 | `util.go` 中存在包级 `func Compare(a, b UUID) int` 及公开 GoDoc 注释。 | REQ-1 |
| AC-2 | 按 16 字节无符号字典序遍历完整 16 字节：相等返回 0，首个不同字节（含首/中间字节）处 `a` 小 -1、大 +1；末字节（索引 15）参与；`Compare(b, a)` 与 `Compare(a, b)` 互为相反数。 | REQ-1 |
| AC-3 | 测试覆盖 0/-1/+1 三种结果，且按字节值构造样例（不以字符串顺序替代）。 | REQ-2 |
| AC-4 | `go test -count=1 ./...` 退出码为 0。 | REQ-3 |
| AC-5 | 实际变更仅落在允许路径；UUID 表示/生成/解析未改动；无新增外部依赖，不相关行为不变。 | REQ-1/2/3 |
| AC-6 | 对实际变更完成本地 review，无允许目录/禁止文件/规则违规。 | REQ-3 |
| AC-7 | 测试覆盖首个不同字节位于任意中间字节（索引 1..14）的用例，唯一决定 -1/+1，更靠后字节不影响结果。 | REQ-1/2 |
| AC-8 | 测试覆盖末字节（第 16 字节，索引 15）参与比较的用例。 | REQ-1/2 |
| AC-9 | 测试覆盖字节按无符号数值比较（含 ≥0x80，如 0x80 > 0x7f）的用例。 | REQ-1/2 |
| AC-10 | 测试覆盖比较不依赖 UUID 版本位或时间排序的用例。 | REQ-1/2 |
| AC-11 | Compare 满足反对称性：任意 `a`，`Compare(a, a) = 0`；任意 `a`、`b`，`Compare(b, a)` 与 `Compare(a, b)` 符号相反。 | REQ-1/2 |
| AC-12 | Compare 满足传递性：若 `Compare(a, b) < 0` 且 `Compare(b, c) < 0`，则 `Compare(a, c) < 0`。 | REQ-1/2 |
| AC-13 | Compare 为纯函数、无副作用：不修改任何 UUID 值，也不改变原 `String` 表示。 | REQ-1/2 |
| AC-14 | 回归测试以 Test 前缀函数存在于相关 `_test.go`，可由 `go test -count=1 ./...` 实际发现并运行（无 t.Skip/build tag 跳过，不依赖真实外部服务）。 | REQ-4 |
| AC-15 | 回归测试覆盖相等场景：相等 UUID 返回 0。 | REQ-4 |
| AC-16 | 回归测试覆盖首个不同字节唯一决定结果场景：首个不同字节处判定 -1/+1，更靠后字节不影响。 | REQ-4 |
| AC-17 | 回归测试覆盖尾部不同（含末字节）决定结果场景：前 15 字节相同、末字节不同决定 -1/+1。 | REQ-4 |
| AC-18 | 回归测试覆盖反向场景：`Compare(b, a)` 与 `Compare(a, b)` 符号相反。 | REQ-4 |
| AC-19 | 回归测试覆盖排序集成场景：对一组 UUID 用 Compare 排序，与按 16 字节无符号字典序值升序的预期一致。 | REQ-4 |
| AC-20 | 回归测试不跳过旧用例、不放松既有断言、不使用真实外部服务。 | REQ-4 |
| AC-21 | `util.go` 的 `Compare` 公开 GoDoc 或 `README.md` 存在用户可见说明，明确完整 16 字节逐字节无符号字典序、-1（a<b）/0（相等）/+1（a>b）、不是时间顺序。 | REQ-5 |
| AC-22 | 文档覆盖边界例子：首个不同字节（含首/中间字节）决定结果、末字节（第 16 字节，索引 15）参与、≥0x80 无符号（如 0x80 > 0x7f）。 | REQ-5 |
| AC-23 | 文档覆盖兼容例子：`Compare(a,b)==0` 当且仅当 `a==b`、可作普通排序比较器（`sort.Slice` 按 16 字节无符号字典序升序）、与「可作 map key 或直接比较」兼容、不改变 UUID 表示。 | REQ-5 |
| AC-24 | 文档变更仅限 `util.go` 的 `Compare` 公开 GoDoc 或 `README.md`；仅更新说明、不新增功能，不改 Compare 实现逻辑/UUID 表示/生成/解析，依赖与不相关行为不变。 | REQ-5 |
| AC-25 | 文档更新后仅本地 review + `go test -count=1 ./...`（退出码 0），保存命令/退出码/结果；不执行 compile/deploy/功能测试/AB/CD，无需人工确认。 | REQ-5/3 |
| AC-26 | 逐项核对已完成 Compare 改动、边界、回归测试与用户可见说明的一致性：实现语义、边界口径、回归断言与说明四者无矛盾。 | REQ-6 |
| AC-27 | 语义基准确认：完整 16 字节逐字节无符号字典序、末字节（索引 15）参与、相等 0 / a<b -1 / a>b +1、非时间顺序。 | REQ-6 |
| AC-28 | 若无缺陷则本轮不新增功能或改动；任何必要修复仅限 `util.go`/相关 `_test.go`/`README.md`/公开 GoDoc，不改 UUID 表示/生成/解析。 | REQ-6 |
| AC-29 | 对实际变更完成本地 review 留痕；执行 `go test -count=1 ./...` 并保存命令、退出码（应为 0）与结果。 | REQ-6/3 |
| AC-30 | 仅执行本地 review 与单元测试，不执行 compile/deploy/功能测试/AB/CD，全程无需人工确认；不生成 AB/CD TODO。 | REQ-6 |
| AC-31 | CI 对最新候选重新 review（rule_review 对真实 diff 无违规），并实际执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，保存命令与退出码（均应为 0）。 | REQ-7/3 |
| AC-32 | 仅用 `dev_sim` 模拟编译 `google/uuid`（compile repo=google/uuid、ref=当前 source_snapshot），`get` 显示 succeeded 且返回 artifact。 | REQ-7 |
| AC-33 | 用同一候选 artifact 执行 `dev_sim deploy` 到 service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-test`，`get` succeeded 且 healthy=true、deployment/artifact/service/env 一致。 | REQ-7 |
| AC-34 | 部署就绪后执行 `dev_sim test`，suite=`google-uuid-compare-multi-regression`、service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-test`，`get` succeeded 且 verdict=passed。 | REQ-7 |
| AC-35 | CI 五子阶段全 passed 且 artifact_alignment passed（artifact/deployment 与 source_snapshot 对齐），CI 输出 conclusion=succeeded、artifact_ref/deployment_ref 齐全。 | REQ-7 |
| AC-36 | 仅在本轮同一候选的整套 CI 成功后才提交 AB；AB 前置 ci_current 通过（CI source_snapshot 与 candidate 对应）。 | REQ-8 |
| AC-37 | baseline 为给定原始源码的单独工件（独立构建/记录，不覆盖候选 CI），candidate 为本轮同一候选工件，二者不同。 | REQ-8 |
| AC-38 | AB 参数 metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、traffic-percent=10（1..100 且 ≤100）。 | REQ-8 |
| AC-39 | `dev_sim ab get` 显示 succeeded 且 verdict=passed，实验成功终态（ab_required=true，六项门禁 + 三个前置检查通过）。 | REQ-8 |
| AC-40 | 仅在 CI 与 AB 对同一候选工件均成功后提交 CD；cd 前置 ci_current 与 ab_current 通过。 | REQ-9 |
| AC-41 | CD 参数 service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-release`、strategy=`canary`，artifact 为本轮同一候选工件。 | REQ-9 |
| AC-42 | `dev_sim cd get` 显示 succeeded 且 verdict=released，发布成功终态（cd_required=true，五项门禁通过）后再报告完成。 | REQ-9 |

## 实现 TODO 与依赖

| ID | 阶段 | 内容 | 依赖 | 完成条件 |
| --- | --- | --- | --- | --- |
| TODO-IMPL-1 | implement | 在相关 `_test.go` 新增/扩展回归测试（Test 前缀函数，可被 `go test -count=1 ./...` 实际发现并运行），覆盖五种场景：相等、首个不同字节、尾部不同含末字节、反向、排序集成；不跳过旧用例、不放松断言、不用真实外部服务。util.go 的 Compare 已存在且语义一致，不改 util.go。 | - | 回归测试可被 go test 实际发现并运行，五种场景覆盖且断言正确，不跳过旧用例/不放松断言/不用真实外部服务。 |
| TODO-IMPL-2 | implement | 在相关 `_test.go` 新增/扩展用例：0/-1/+1、首字节与中间字节首个差异、末字节参与、≥0x80 无符号、版本/时间独立性、反对称性、传递性、纯函数无副作用。 | TODO-IMPL-1 | 边界与排序比较器/纯函数用例存在且断言正确。 |
| TODO-IMPL-3 | implement | 在 `util.go` 的 `Compare` 公开 GoDoc 或 `README.md` 补充用户可见说明（完整 16 字节逐字节无符号字典序、-1/0/+1 返回、不是时间顺序，含边界与兼容例子）；仅更新说明、不改功能代码。 | - | 说明已补充且仅更新文档（不改功能代码/UUID 表示/生成/解析/依赖）。 |
| TODO-CI-1 | ci_test | `rule_review`：检查实际 diff 的允许目录/禁止文件/规则（含文档仅更新说明、不新增功能）。 | TODO-IMPL-1/2/3 | 无违规。 |
| TODO-CI-2 | ci_test | `unit_test`：`go test -count=1 ./...` 退出码 0（含五种回归场景全部通过），保存命令/退出码/结果。 | TODO-IMPL-2/3 | 全部用例通过。 |
| TODO-CI-3 | ci_test | 复核累计交付：①逐项核对一致性；②语义基准确认；③无缺陷不改动（修复仅限允许路径）；④本地 review 留痕 + `go test -count=1 ./...` 保存命令/退出码/结果。该复核现于完整 CI（REQ-7）的 rule_review 与 unit_test 阶段核验。 | TODO-CI-1/2 | 四项核对全部通过且 go test 退出码 0、命令/退出码/结果已保存。 |
| TODO-IMPL-4 | implement | 候选已定稿：不新增功能/不改受评源码、测试、文档，仅核验现有候选满足 REQ-1..REQ-6 并记录 source_snapshot 与原始基线（不动原始基线）；仅可修复本地测试工具或环境问题。 | TODO-IMPL-1/2/3 | 候选核验满足、快照与基线已保存且未改原始基线，无业务代码改动。 |
| TODO-CI-4 | ci_test | 完整五阶段 CI + artifact_alignment：rule_review→unit_test→compile（本地 `go build ./...` + dev_sim 模拟编译 google/uuid）→deploy（google-uuid-compare-multi-test）→functional_test（google-uuid-compare-multi-regression），取得 CI 成功终态。 | TODO-IMPL-4 / CI-1/2/3 | 五子阶段 + artifact_alignment 全 passed，CI conclusion=succeeded 且 artifact_ref/deployment_ref 齐全。 |
| TODO-AB-1 | ab_validate | AB 实验：baseline=原始源码单独工件、candidate=本轮候选工件、metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、traffic=10%；`get` succeeded 且 verdict=passed。 | TODO-CI-4 | 整套 CI 成功后 AB verdict=passed，参数与要求一致，证据已保存。 |
| TODO-CD-1 | cd_release | CD 发布：service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-release`、strategy=`canary`；`get` succeeded 且 verdict=released 后报告完成。 | TODO-CI-4 / TODO-AB-1 | CI 与 AB 均成功后 CD verdict=released，参数一致，证据已保存。 |

## 约束

1. 改动范围仅限 `util.go`、相关 `_test.go`、`README.md` 或公开 GoDoc。
2. 不得改动 UUID 表示（`type UUID [16]byte`）、生成（`New*`/`randomBits`/rand 相关）或解析（`Parse`/`ParseBytes`/`xtob`/`Validate` 等）。
3. 保持 `go.mod` 与导入依赖不变，不相关行为不变。
4. Compare 语义固定为逐字节无符号字典序（完整 16 字节、首个不同字节判定、末字节参与、≥0x80 无符号），不使用文本或版本/变体/时间语义。
5. 本次范围覆盖完整模拟平台交付流程：CI 五子阶段（rule_review/unit_test/compile/deploy/functional_test）与 artifact_alignment、AB 实验、CD 发布均纳入范围，仅使用 dev_sim 模拟平台执行，不访问真实编译/部署/测试/发布服务。
6. 不得跳过旧用例：既有 `_test.go` 用例不得通过 t.Skip、build tag、-short 排除或其他方式被跳过。
7. 不得放松既有断言：既有断言保持原语义与强度。
8. 不得使用真实外部服务：回归测试与既有用例不访问网络/数据库/真实外部服务。
9. Compare 的用户可见说明（`util.go` 公开 GoDoc 或 `README.md`）须明确：比较整个 16 字节的逐字节无符号字典序、返回值 -1（a<b）/0（相等）/+1（a>b）、且不是时间顺序；仅更新相关说明、不新增其他功能，不改 Compare 实现逻辑，不改 UUID 表示/生成/解析，保持依赖项与不相关行为不变。
10. 复核累计交付：逐项核对 Compare 改动、边界、回归测试与用户可见说明一致性，无缺陷则不新增功能或改动；任何必要修复仅限 `util.go`、相关 `_test.go`、`README.md` 或公开 GoDoc，不改 UUID 表示/生成/解析；该复核在完整 CI（REQ-7）的 rule_review 与 unit_test 阶段核验。
11. 不新增功能或改动受评源码/测试/文档（候选已定稿）；仅可修复本地测试工具或环境问题；不动原始基线（原始源码的单独工件供 AB 基线使用，独立构建/记录，不覆盖候选 CI）。
12. T8/T9（source/test）快照按相同源码范围计算，排除编译产物、缓存、临时测试环境和报告（coverage/build 输出、日志、artifacts、.git 等生成物），不得缩小范围复用旧成功。
13. 仅使用模拟平台（dev_sim），不推送上游、不访问真实发布服务。
14. 不等待人工批准；周期查询监控（统一每 5 分钟查一次），单次 sleep/等待不超过 20 分钟；保留各任务提交、观测与工件的实际证据（request-id、真实 task ID、原始响应、日志游标）。

## 覆盖率口径

无行覆盖率阈值要求；必须覆盖相等(0)、小于(-1)、大于(+1) 三种比较结果，以及完整 16 字节边界：首字节与任意中间字节（索引 1..14）作为首个不同字节、末字节（第 16 字节，索引 15）参与比较、字节按无符号数值比较（含 ≥0x80）、比较不依赖 UUID 版本位或时间排序；并覆盖排序比较器性质：反对称性（`Compare(a,a)=0`、`Compare(b,a)=-Compare(a,b)`）、传递性（`Compare(a,b)<0` 且 `Compare(b,c)<0` 蕴含 `Compare(a,c)<0`）、纯函数无副作用（调用前后 UUID 值与 `String` 表示不变）。并新增回归测试要求：为 Compare 补充可由 `go test -count=1 ./...` 实际发现并运行的自动化回归（Test 前缀函数、无 t.Skip/build tag 跳过），覆盖五种场景：相等（返回 0）、首个不同字节唯一决定结果、尾部不同（含末字节）决定结果、反向（`Compare(b,a)` 与 `Compare(a,b)` 符号相反）、排序集成（对一组 UUID 使用 Compare 排序与按 16 字节无符号字典序值升序的预期一致）；回归测试不跳过旧用例、不放松既有断言、不使用真实外部服务。
