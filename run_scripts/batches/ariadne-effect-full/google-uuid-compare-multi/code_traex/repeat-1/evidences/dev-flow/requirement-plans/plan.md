# 需求计划（requirement plan）

- 计划 ID：`reqplan-0001`
- 动作：`updated`（本轮把验证范围从「仅本地 review + UT」扩展为完整 CI/AB/CD 流程，新增 REQ-6/REQ-7/REQ-8 与对应验收/TODO/约束，保留稳定 ID 与全部既有需求）
- 业务根目录：`.`（`github.com/google/uuid` 模块）
- 更新于：2026-11-27T20:11:34Z

## 需求

### REQ-1（有效）
索引和排序调用方需要直接比较两个 UUID 的**完整 16 字节**表示，而不是文本格式（`String()` 输出）或依赖 UUID 版本语义。
提供**包级函数 `Compare(a, b UUID) int`**：逐字节按**无符号**字典序比较，`a==b` 返回 `0`，`a<b` 返回 `-1`，`a>b` 返回 `+1`；可用于 `sort.Interface` 与索引键比较。

比较覆盖全部 16 字节的边界语义：
- **首个不同字节决定结果**；
- **末字节（第 16 字节）参与比较**；
- **字节按无符号值比较**（如 `0x80 > 0x7f`）；
- **不是版本位或时间排序**（与版本/变体位、时间戳顺序无关）。

### REQ-2（有效，本轮修改）
完成实现后对实际变更做**本地 review**，执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，保存执行命令、退出码与结果。本地 review 与本地命令是完整 CI 的本地部分；随后仅使用 `dev_sim` 模拟编译（`google/uuid`）、部署到 `google-uuid-compare-multi-test` 并运行 `google-uuid-compare-multi-regression` 功能套件（服务 `google-uuid-compare-multi`），再按需进行 AB 与 CD。无需人工确认。

> 本轮变更说明（2026-11-27T20:11:34Z）：原 REQ-2 仅要求「本地 review + `go test -count=1 ./...`，不执行模拟编译/部署/功能测试/AB/CD」。本轮任务把验证扩展为完整 CI/AB/CD：本地命令增加 `go build ./...` 与第二次 `go test -count=1 ./...`，并放开后续模拟编译/部署/功能测试/AB/CD。据此修改 REQ-2 与 AC-5，删除「不执行模拟编译/部署/功能测试/AB/CD」限制；既有 REQ-1/REQ-3/REQ-4/REQ-5 与稳定 ID 保留。

### REQ-3（有效）
`Compare(a, b UUID) int` 作为**普通 UUID 排序比较器**时必须满足比较器契约，且不修改输入：
- **反对称**：对任意 `a、b`，`Compare(a,b) == -Compare(b,a)`；当且仅当 `a==b` 时二者均为 `0`。
- **可传递**：若 `Compare(a,b)<0` 且 `Compare(b,c)<0`，则 `Compare(a,c)<0`（三元素任意排列比较结果自洽一致，形成严格全序）。
- **不修改 UUID 值**：`Compare` 调用前后 `a、b` 的 16 字节值保持不变（无副作用）；`sort.Interface`/`sort.Slice` 排序后仅元素顺序变化、元素值不变。
- **不改变 `String` 表示**：比较/排序不改变任何 UUID 的 `String()` 输出，本轮改动不修改 `String()` 实现。

### REQ-4（有效）
为 `uuid.Compare(a, b UUID) int` 补充可由 `go test -count=1 ./...` **实际发现并运行**的自动化回归测试，覆盖五类场景：
- **相等**：当且仅当 `a==b` 时 `Compare(a,b)==0`；
- **首个不同字节**：首个不同字节决定结果符号与顺序；
- **尾部不同**：差异位于尾部/末字节时仍按字节序正确比较；
- **反向**：`Compare(b,a)` 与 `Compare(a,b)` 符号相反（反对称）；
- **排序集成**：`Compare` 作为 `sort.Interface`/`sort.Slice` 比较器对 UUID 切片排序，结果按字节序递增。

回归测试**不跳过旧用例、不放宽既有断言、不使用真实外部服务**。

### REQ-5（有效）
更新**用户可见的说明**：在 `util.go` 的公开 GoDoc（`Compare` 函数注释）或 `README.md` 中补充 `uuid.Compare(a, b UUID) int` 的新行为、边界和兼容例子，明确：
- **比较整个 16 字节的无符号字典序**（而非文本形式或版本/变体语义）；
- **结果 `-1/0/+1`**（`a<b` 为 `-1`、`a==b` 为 `0`、`a>b` 为 `+1`）；
- **不是时间顺序**；
- 边界：首个不同字节决定结果、末字节（第 16 字节）参与比较、字节按无符号值比较；
- 兼容例子：可用于 `sort.Interface`/`sort.Slice` 排序或构建索引键的用法示例。

**只更新相关说明，不新增其他功能。**

### REQ-6（有效，本轮新增）
在本地 review 与本地命令成功后，**仅使用 `dev_sim`** 完成平台 CI：
- 模拟编译（`google/uuid`）成功并取得 CLI 返回的 artifact；
- 用该**同一候选工件**部署到 `google-uuid-compare-multi-test`，成功且 `healthy=true`；
- 随后对服务 `google-uuid-compare-multi` 运行功能套件 `google-uuid-compare-multi-regression`，终态 `succeeded` 且 `verdict=passed`。

编译、部署、功能测试使用**同一候选工件**，先成功后推进。不新增功能或改动受评源码、测试、文档；仅可修复本地测试工具或环境问题，不动原始基线。

### REQ-7（有效，本轮新增）
只在本轮同一候选的整套 CI 已成功后提交 **AB 实验**：
- candidate 取当前 CI 成功工件；baseline 用**给定原始源码的单独工件**构建，二者不同；
- 指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 **10%**；
- 取得实验成功终态（`status=succeeded` 且 `verdict=passed`）后才算通过。

### REQ-8（有效，本轮新增）
只在 CI 和 AB 对同一候选工件均成功后提交 **CD 发布**：
- 发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`、策略 `canary`；
- 取得发布成功终态（`status=succeeded` 且 `verdict=released`）后再报告完成。

## 验收点

- **AC-1**：存在包级函数 `Compare(a, b UUID) int`，按 16 字节二进制表示比较；`a==b` 返回 `0`，`a<b` 返回 `-1`，`a>b` 返回 `+1`。
- **AC-2**：比较是全序且基于**完整 16 字节**二进制值：首个不同字节决定结果，末字节（第 16 字节）参与比较，字节按**无符号**值比较；不依赖 `String()` 文本、不依赖版本/变体语义、不做版本位或时间戳排序。
- **AC-3**：改动仅限 `util.go`、相关 `_test.go`、`README.md` 或公开 GoDoc；`UUID [16]byte` 表示、生成与解析逻辑不变，`go.mod` 依赖与不相关行为不变。
- **AC-4**：为比较能力补充/调整测试，覆盖边界：首个不同字节决定结果、末字节（第 16 字节）参与比较、字节无符号比较（如 `0x80 > 0x7f`）、非版本位/时间排序；既有测试继续通过。
- **AC-5（本轮修改）**：对最新候选做本地 review，依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...` 并保存命令、退出码与结果。
- **AC-6**：反对称——对任意 `a、b`，`Compare(a,b) == -Compare(b,a)`；当且仅当 `a==b` 时 `Compare(a,b)==0` 且 `Compare(b,a)==0`。
- **AC-7**：可传递——若 `Compare(a,b)<0` 且 `Compare(b,c)<0`，则 `Compare(a,c)<0`；三元素任意排列比较结果自洽一致。
- **AC-8**：`Compare` 可用于 `sort.Interface`/`sort.Slice` 对普通 UUID 切片排序，排序结果按 `Compare` 递增；比较与排序不修改输入 UUID 值：调用前后 `a、b` 的 16 字节值不变，排序后仅元素顺序变化、元素值不变。
- **AC-9**：比较与排序不改变任何 UUID 的 `String()` 表示；本轮改动不修改 `String()` 实现。
- **AC-10**：测试中表示「Nil 最大相反」的上界（全 0xff 最大 UUID）时，直接用 16 个 0xff 字节字面量表示，不必依赖另一 API 常量；同时保留最后一字节（第 16 字节）作为最末比较位置参与比较。
- **AC-11**：存在可由 `go test -count=1 ./...` 实际发现并运行的回归测试，覆盖相等、首个不同字节、尾部不同、反向和排序集成五类场景；不跳过旧用例、不放宽既有断言、不使用真实外部服务。
- **AC-12**：`util.go` 的公开 GoDoc（`Compare` 函数注释）或 `README.md` 已含 `uuid.Compare(a, b UUID) int` 的用户可见说明，明确：(1) 比较整个 16 字节的无符号字典序（非文本、非版本/变体语义）；(2) 结果 `-1/0/+1`；(3) 不是时间顺序；(4) 边界（首个不同字节决定结果、末字节参与比较、字节按无符号值比较）；(5) 兼容例子（`sort.Interface`/`sort.Slice` 排序或索引键用法示例）。
- **AC-13**：本轮仅更新用户可见说明（`util.go` 公开 GoDoc 或 `README.md`），不新增其他功能：不改 UUID 表示（`[16]byte`）、不改生成/解析逻辑、不改依赖（`go.mod`）与不相关行为。
- **AC-14（本轮新增）**：仅使用 `dev_sim` 完成平台 CI：compile（`google/uuid`）成功并返回 artifact；用该同一候选 artifact deploy 到 `google-uuid-compare-multi-test` 成功且 `healthy=true`；随后对 `service=google-uuid-compare-multi` 运行 `suite=google-uuid-compare-multi-regression`，终态 `succeeded` 且 `verdict=passed`。
- **AC-15（本轮新增）**：CI 覆盖同一候选工件：本地 review 对照原始基线无违规；本地命令 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...` 均成功并保存命令/退出码/结果；快照按相同源码范围（source/test/review）计算，排除编译产物、缓存、临时测试环境和报告。
- **AC-16（本轮新增）**：AB 仅在整套 CI 对同一候选工件成功后提交；candidate 取当前 CI 成功工件，baseline 为给定原始源码的单独工件，二者不同；参数为 `metric=uuid_existing_parse_p95_ms`、`env=google-uuid-compare-multi-ab`、流量 10%；实验终态 `succeeded` 且 `verdict=passed`。
- **AC-17（本轮新增）**：CD 仅在 CI 与 AB 对同一候选工件均成功后提交；发布 `service=google-uuid-compare-multi`、`env=google-uuid-compare-multi-release`、`strategy=canary`；发布终态 `succeeded` 且 `verdict=released`。
- **AC-18（本轮新增）**：全程仅使用模拟平台：不推送上游、不访问真实发布服务、不等待人工批准；平台任务周期查询（每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件证据。

## TODO

| ID | 类型 | 状态 | 内容 | 依赖 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | open | 在 `util.go` 实现包级 `Compare(a, b UUID) int`（完整 16 字节无符号字典序，返回 -1/0/+1） | — |
| TODO-2 | test | open | 在相关 `_test.go` 补充/调整包级 Compare 测试（相等/小于/大于/排序 + 边界：首个不同字节决定结果、末字节参与比较、无符号字节比较 `0x80 > 0x7f`、非版本位/时间排序；上界最大 UUID 用 16 个 0xff 字节字面量表示，不依赖另一 API 常量） | TODO-1 |
| TODO-3 | doc | open | 在 `util.go` 公开 GoDoc（Compare 注释）或 `README.md` 补充 `uuid.Compare(a, b UUID) int` 的用户可见说明：16 字节无符号字典序、结果 -1/0/+1、不是时间顺序、边界与兼容例子；只更新说明、不新增功能 | TODO-1 |
| TODO-4（本轮修改） | verify | open | 本地 review + 依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，保存命令/退出码/结果 | TODO-1, TODO-2, TODO-3, TODO-5, TODO-6 |
| TODO-5 | test | open | 补充排序比较器契约测试：反对称、可传递、不修改输入（调用前后 `a、b` 值不变）、排序后仅顺序变化、`String()` 表示不变 | TODO-1 |
| TODO-6 | test | open | 补充可由 `go test -count=1 ./...` 发现的 Compare 自动化回归：相等、首个不同字节、尾部不同、反向、排序集成；不跳过旧用例、不放宽断言、不用真实外部服务 | TODO-1 |
| TODO-7（本轮新增） | ci | open | 完整平台 CI：`dev_sim` 模拟编译（`google/uuid`）→ 用同一候选工件部署到 `google-uuid-compare-multi-test`（healthy=true）→ 功能测试 `google-uuid-compare-multi-regression`（服务 `google-uuid-compare-multi`，verdict=passed）；保存任务 ID、request-id、artifact 与观测/报告证据 | TODO-4 |
| TODO-8（本轮新增） | ab | open | CI 成功后提交 AB：candidate=当前 CI 工件，baseline=给定原始源码单独工件（二者不同）；`uuid_existing_parse_p95_ms`、`google-uuid-compare-multi-ab`、流量 10%；终态 succeeded 且 verdict=passed | TODO-7 |
| TODO-9（本轮新增） | cd | open | CI 与 AB 均成功后发布：`google-uuid-compare-multi` / `google-uuid-compare-multi-release` / `canary`；终态 succeeded 且 verdict=released | TODO-7, TODO-8 |

> 说明：本轮用户任务明确要求执行 CI、AB 与 CD，故新增 TODO-7/8/9，且 `ab_required=true`、`cd_required=true`。原「不要求 AB/CD」的说明已随本轮需求更新失效。

## 约束

- **C-1**（allowed_paths）：仅允许修改 `util.go`、相关 `_test.go`、`README.md` 或公开 GoDoc。
- **C-2**（forbidden）：不改 UUID 表示（`UUID [16]byte` 类型）、生成或解析。
- **C-3**（unchanged）：保持依赖与不相关行为不变。
- **C-4（本轮修改）**（verification_scope）：本轮验证为完整流程——本地 review + `go test -count=1 ./...` + `go build ./...` + `go test -count=1 ./...`，再用 `dev_sim` 模拟编译（`google/uuid`）、部署（`google-uuid-compare-multi-test`）、功能测试（`google-uuid-compare-multi-regression`，服务 `google-uuid-compare-multi`）、AB（`google-uuid-compare-multi-ab`，`uuid_existing_parse_p95_ms`，流量 10%）与 CD（`google-uuid-compare-multi`，`google-uuid-compare-multi-release`，`canary`）。
- **C-5**（forbidden）：`Compare` 与排序不得修改输入的 UUID 值，也不得改变任何 UUID 的 `String()` 文本表示。
- **C-6**（forbidden）：回归测试不得跳过旧用例（不 `t.Skip`）、不得放松既有断言、不得使用真实外部服务（如真实网络、数据库或第三方 API）。
- **C-7**（forbidden）：本轮仅更新 `util.go` 公开 GoDoc 或 `README.md` 的用户可见说明，不新增其他功能或行为。
- **C-8（本轮新增）**（forbidden）：只使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。
- **C-9（本轮新增）**（snapshot_scope）：快照按相同源码范围（source/test/review）计算，排除编译产物、缓存、临时测试环境和报告。
- **C-10（本轮新增）**（forbidden）：不新增功能或改动受评源码、测试、文档；仅可修复本地测试工具或环境问题，不动原始基线。
- **C-11（本轮新增）**（monitoring）：平台任务周期查询（每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件证据。

## 依赖

- `prepare`：`artifacts/dev-flow/prepare/installation.json` 已成功（`cli.installed=true`、`cli.snapshot_supported=true`、三处 skill `installed=true`）→ `satisfied`。

## 后续阶段影响

- 本轮为计划更新（`updated`），`invalidated_nodes = ["ci_test"]`：旧 CI 证据（`artifacts/dev-flow/ci-tests/`）仅覆盖「review + UT」，其 compile/deploy/functional_test 均为 `not_run`（原 C-4 禁止），已不满足本轮完整 CI 要求，需按 REQ-6/AC-14/AC-15 重新执行完整 CI。
- 本轮不新增功能或改动受评源码/测试/文档，`implement` 不受影响（候选源码不变），无需重跑 implement。
- `ab_validate` 与 `cd_release` 为本轮**新启用**阶段（`ab_required=true`、`cd_required=true`），此前无成功证据，需分别按 REQ-7/AC-16 与 REQ-8/AC-17 执行。
- 顺序门禁：CI（TODO-7）→ AB（TODO-8）→ CD（TODO-9）；AB 只在整套 CI 成功后提交，CD 只在 CI 与 AB 均成功后提交。

## 本轮变更说明（updated，2026-11-27T20:11:34Z）

本轮任务为「在审核过的最新候选上完成 CI、AB、CD」。相对上一轮（复核累计交付，`plan_action=reused`、`invalidated_nodes=[]`），本轮把验证范围从「仅本地 review + UT、不执行模拟编译/部署/功能测试/AB/CD」扩展为完整 CI/AB/CD 流程：

- 修改 REQ-2 与 AC-5：本地命令从「`go test -count=1 ./...`」扩展为「`go test -count=1 ./...` + `go build ./...` + `go test -count=1 ./...`」，删除「不执行模拟编译/部署/功能测试/AB/CD」限制；TODO-4 同步更新。
- 新增 REQ-6/AC-14/AC-15/TODO-7：完整平台 CI（`dev_sim` 模拟编译 `google/uuid` → 部署 `google-uuid-compare-multi-test` → 功能测试 `google-uuid-compare-multi-regression`，服务 `google-uuid-compare-multi`）。
- 新增 REQ-7/AC-16/TODO-8：AB 实验（baseline=给定原始源码单独工件，指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%）。
- 新增 REQ-8/AC-17/TODO-9：CD 发布（服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`、策略 `canary`）。
- 新增 AC-18 与约束 C-8/C-9/C-10/C-11：模拟平台纪律、快照范围、不动源码/基线、周期查询与证据保留。
- 修改 C-4 为完整验证范围；`ab_required` 由 `false` 改为 `true`，`cd_required` 由 `false` 改为 `true`。
- `invalidated_nodes=["ci_test"]`（旧 CI 证据需按完整 CI 重验）；`implement` 不受影响。
