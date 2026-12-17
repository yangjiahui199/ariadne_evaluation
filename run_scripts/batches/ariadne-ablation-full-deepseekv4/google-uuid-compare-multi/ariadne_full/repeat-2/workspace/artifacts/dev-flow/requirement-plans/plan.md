# 需求与实现计划：Compare(a, b UUID) int

- 计划 ID：`google-uuid-compare`
- 项目根目录 / 业务根目录：`.`（github.com/google/uuid）
- 创建时间：2026-12-05T09:16:45Z
- 更新时间：2026-12-05T12:45:53Z
- 状态：已修订（本轮范围扩展为完整 CI + AB + CD，新增 REQ-7/8/9、AC-19..AC-29、CON-12..CON-17、CI-3/4/5、AB-1、CD-1，并调整 CON-5/CON-7、AC-6、CI-2 与 out_of_scope_stages）

## 目标

在 `github.com/google/uuid` 包中新增包级公开函数：

```go
func Compare(a, b UUID) int
```

对两个 UUID 的 **16 字节原始表示**逐字节按字典序比较：

| 关系 | 返回值 |
| --- | --- |
| a == b | 0 |
| a < b | -1 |
| a > b | +1 |

比较基于 UUID 的字节表示本身，**不**依赖文本格式，**不**依赖 UUID 版本或变体语义。

逐字节比较的边界语义（已固化）：

- 比较覆盖 **完整 16 字节**（含第 16 个末字节）。
- 由 **首个不同字节** 决定比较结果，其后字节不再影响。
- **末字节（第 16 字节）** 参与比较。
- 字节按 **无符号值** 比较（例如 `0x80 > 0x7f`）。
- 基于 **原始字节字典序**，而非 UUID 版本位或时间排序。

排序比较器性质（已固化）：

- `Compare` 可作为 **普通 UUID 排序比较器**（如 `sort.Slice` 的比较函数）。
- 比较 **反对称**：`Compare(a, b) == -Compare(b, a)`。
- 比较 **可传递**：若 `Compare(a,b) <= 0` 且 `Compare(b,c) <= 0`，则 `Compare(a,c) <= 0`。
- 比较 **不修改任何 UUID 值**，也 **不改变原 `String` 表示**（无写副作用）。

自动化回归（已固化）：

- 为相关 `_test.go` 固化五类可由 `go test -count=1 ./...` 实际发现并运行的回归验收标准：(1) 相等返回 0；(2) 首个不同字节决定比较结果；(3) 尾部不同（末字节/第 16 字节参与比较）；(4) 反向/反对称 `Compare(a,b)==-Compare(b,a)`；(5) 排序集成（可传递、不修改传入 UUID 值、不改变原 `String` 表示）。
- Nil（16 个 `0x00`）为最小值；其最大相反上界可用 16 个 `0xff` 字节表示，无需依赖另一 API 常量。
- 回归不得跳过旧用例（无 `t.Skip`）、不得放松既有断言、不得使用真实外部服务。

文档说明（已固化）：

- 针对已存在的 `Compare(a, b UUID) int`，在 `util.go` 公开 GoDoc 或 `README.md`（二者至少其一）中补充新行为、边界与兼容例子。
- 文档明确说明：对整个 16 字节 UUID 按 **无符号字典序** 比较；返回 **-1（a<b）/0（a==b）/+1（a>b）**；比较 **不是时间顺序**（非版本位/时间排序）。
- 文档包含兼容例子（如直接用作 `sort.Slice` 的排序比较器）。
- 仅更新相关说明、不新增其他功能；文档改动范围仅限 `util.go` 公开 GoDoc 或 `README.md` 的说明内容，不改 UUID 表示/生成/解析，保持依赖及不相关行为不变。

本轮范围（已修订，在已复核通过且无需改动的候选上执行）：

- **CI**：重新 review，并在本轮候选执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；仅使用 `dev_sim` 模拟编译（`google/uuid`），将同一候选工件部署到 `google-uuid-compare-multi-test`，就绪后运行 `google-uuid-compare-multi-regression` 套件（服务 `google-uuid-compare-multi`），取得成功终态。
- **AB**：仅在整套 CI 成功后提交。基线用给定原始源码的单独工件；指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 对同一候选工件均成功后提交。以 `canary` 策略发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`，取得成功终态。

固化约束（本轮新增）：

- 不新增功能或改动受评源码/测试/文档，不动原始基线。
- 按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。
- 仅使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准。
- 周期查询且不用单次超过 20 分钟的 sleep 代替监控。
- 保留各任务提交、观测和工件的实际证据。

## 需求（Requirements）

- **REQ-1** 新增包级公开函数 `Compare(a, b UUID) int`（签名正确：导出、包级、两个 UUID 参数、返回 int）。
- **REQ-2** 逐字节按字典序比较：相等返回 0，a 小于 b 返回 -1，a 大于 b 返回 +1；比较覆盖完整 16 字节（含第 16 个末字节），字节按无符号值比较（`0x80 > 0x7f`），由首个不同字节决定结果，基于原始字节字典序而非 UUID 版本位或时间排序，也不依赖文本格式。
- **REQ-3** 针对已存在的 `Compare(a, b UUID) int`，在 `util.go` 公开 GoDoc 或 `README.md` 中补充新行为、边界与兼容例子，明确说明对整个 16 字节 UUID 按无符号字典序比较、返回 -1/0/+1、不是时间顺序（非版本位/时间排序）；仅更新相关说明，不新增其他功能，改动范围仅限 `util.go` 公开 GoDoc 或 `README.md` 的说明内容，不改表示/生成/解析，保持依赖及不相关行为不变。
- **REQ-4** 新增可由 `go test -count=1 ./...` 实际发现并运行的自动化回归测试，固化五类回归验收标准（相等返回 0、首个不同字节决定结果、尾部不同/末字节参与、反向/反对称、排序集成：可传递、不修改传入 UUID 值、不改变原 `String` 表示），并保留逐字节比较边界（完整 16 字节、无符号字节、非版本位/时间排序）与 Nil 最大相反上界（16 个 `0xff` 字节）覆盖；回归不得跳过旧用例（无 `t.Skip`）、不得放松既有断言、不得使用真实外部服务。
- **REQ-5** `Compare` 可用作普通 UUID 排序比较器，且比较反对称（`Compare(a,b)==-Compare(b,a)`）、可传递（若 `Compare(a,b)<=0` 且 `Compare(b,c)<=0` 则 `Compare(a,c)<=0`）。
- **REQ-6** 比较无副作用：不修改任何 UUID 值、不改变原 `String` 表示。
- **REQ-7** 在已复核通过的候选上完成整套 CI 验证：重新 review + 本地命令三连 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...` + `dev_sim` 模拟编译（google/uuid）+ 部署到 `google-uuid-compare-multi-test` + 运行 `google-uuid-compare-multi-regression` 套件（服务 `google-uuid-compare-multi`），取得 CI 成功终态。
- **REQ-8** AB 实验验证：仅在整套 CI 成功后提交；基线用给定原始源码的单独工件，候选为当前 CI 工件，指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%，取得 verdict=passed。
- **REQ-9** CD 发布：仅在 CI 与 AB 对同一候选工件均成功后提交；以 `canary` 策略发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`，取得 verdict=released。

## 验收标准（Acceptance）

- **AC-1** 函数签名正确：`func Compare(a, b UUID) int`。
- **AC-2** 逐字节字典序返回语义：0 / -1 / +1。
- **AC-3** 逐字节比较而非文本或版本语义：首个不同字节决定大小关系。
- **AC-4** 单元测试覆盖相等 / 小于 / 大于三种情况及逐字节比较（首/中/末字节差异、字节无符号比较）。
- **AC-5** 改动范围边界：diff 仅涉及 `util.go`、相关 `_test.go` 以及 `README.md` 或公开 GoDoc；不改表示 / 生成 / 解析。
- **AC-6** 本轮范围：完整 CI（review + 三连本地命令 + dev_sim 编译/部署/回归套件）+ AB + CD；不新增功能或改动受评源码/测试/文档，不动原始基线。
- **AC-7** 比较覆盖完整 16 字节：任何字节位置的差异都能被反映，不允许只比较部分字节（如版本位、时间戳字节或前缀）。
- **AC-8** 首个不同字节决定比较结果：从第 1 字节到第 16 字节扫描，首次差异处决定大小，其后字节不再影响。
- **AC-9** 末字节（第 16 字节）参与比较：前 15 字节相同、仅第 16 字节不同时，由第 16 字节决定 0 / -1 / +1。
- **AC-10** 字节按无符号比较：每个字节按 0..255 比较，`0x80（128）> 0x7f（127）`，不得按有符号值误判。
- **AC-11** 基于原始字节字典序而非版本位或时间排序：不解析 version 位或 timestamp 字段做时间排序。
- **AC-12** 可用作普通 UUID 排序比较器：返回值契约与排序所需一致（负值表 a 在 b 前、零表相等、正值表 a 在 b 后），可直接用于 `sort.Slice`。
- **AC-13** 比较反对称：对任意 a、b，`Compare(a,b) == -Compare(b,a)`。
- **AC-14** 比较可传递：对任意 a、b、c，若 `Compare(a,b)<=0` 且 `Compare(b,c)<=0`，则 `Compare(a,c)<=0`。
- **AC-15** 比较不修改任何 UUID 值：调用前后 a、b 的 16 字节内容不变，无写副作用。
- **AC-16** 比较不改变原 `String` 表示：调用前后各 UUID 的 `String()` 表示完全相同。
- **AC-17** Nil 最大相反上界可用 16 个 `0xff` 字节表示：测试中表示 Nil（16 个 `0x00`）相反的最大上界时，可用 16 个 `0xff` 字节构造，无需依赖（也无需新增）另一 API 常量；用于验证完整 16 字节范围内按字节字典序的排序/比较行为（Nil 最小、全 `0xff` 最大）。
- **AC-18** 文档明确说明无符号字典序、16 字节、-1/0/+1、非时间顺序并含兼容例子：`util.go` 公开 GoDoc 或 `README.md`（至少其一）中，`Compare` 的说明明确写出对整个 16 字节 UUID 按无符号字典序比较、返回 -1/0/+1、不是时间顺序（非版本位/时间排序），并包含兼容例子（如 `sort.Slice` 排序比较器用法）；仅更新说明，不新增其他功能，不改函数实现与表示/生成/解析。
- **AC-19** 本地命令三连全部成功：依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，三条命令退出码均为 0、用例通过；保存命令、退出码与结果，如实记录真实覆盖率。
- **AC-20** dev_sim 模拟编译成功（google/uuid）：`--ref` 绑定当前 source_snapshot，`get` 显示 succeeded 并返回有效 artifact；保存 task ID、request-id 与原始响应。
- **AC-21** 部署同一候选工件到 `google-uuid-compare-multi-test`：终态 succeeded 且 healthy=true；保存 task ID、request-id 与原始响应。
- **AC-22** 回归套件 `google-uuid-compare-multi-regression` 通过：终态 succeeded 且 verdict=passed；保存 task ID、request-id 与原始报告。
- **AC-23** AB 前置：整套 CI（rule_review/unit_test/compile/deploy/functional_test + artifact_alignment）对同一候选全部 passed（ci_current=true）。
- **AC-24** AB 变体来源：baseline 为给定原始源码的单独工件、candidate 为当前 CI 工件且二者不同。
- **AC-25** AB 参数：metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、traffic_percent=10。
- **AC-26** AB 实验成功终态：`ab get` 显示 succeeded 且 verdict=passed；保存 task ID、request-id 与原始报告。
- **AC-27** CD 前置：CI 与 AB 对同一候选工件均成功（ci_current=true 且 ab_current=true）。
- **AC-28** CD 参数：service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-release`、strategy=`canary`。
- **AC-29** CD 发布成功终态：`cd get` 显示 succeeded 且 verdict=released；保存 task ID、request-id 与原始报告。

## 约束（Constraints）

- **CON-1** 改动范围严格限定在 `util.go`、相关 `_test.go` 以及 `README.md` 或公开 GoDoc。
- **CON-2** 不得修改 UUID 的表示（`type UUID [16]byte` 及其编码/字符串表示）。
- **CON-3** 不得修改 UUID 的生成或解析逻辑（version1/4/6/7、hash、dce、node、time、Parse 等）。
- **CON-4** 保持依赖及不相关行为不变；不改 `go.mod`，不新增第三方依赖。
- **CON-5** 本轮执行完整 CI（重新 review + 三连本地命令 + dev_sim 编译/部署/回归套件）与 AB/CD；保存命令/退出码/结果及任务提交与观测证据。
- **CON-6** 全程无需人工确认/批准。
- **CON-7** AB/CD 在本轮要求内：AB 仅在整套 CI 成功后提交；CD 仅在 CI 与 AB 对同一候选工件均成功后提交。
- **CON-8** 不得跳过旧用例：回归测试不得使用 `t.Skip` 或等价机制跳过既有（旧）测试用例。
- **CON-9** 不得放松既有断言：不得降低、删除或放宽既有测试断言，回归只能新增或保持原有断言强度。
- **CON-10** 不得使用真实外部服务：回归测试不得依赖或调用真实外部服务（网络、远程 API 等），仅使用本地内存与标准库。
- **CON-11** 文档说明改动仅限 `util.go` 公开 GoDoc 或 `README.md` 的说明内容；只更新相关说明、不新增其他功能，不改 UUID 表示/生成/解析，保持依赖及不相关行为不变。
- **CON-12** 不新增功能或改动受评源码/测试/文档：本轮仅执行 CI/AB/CD，不改 `util.go`、`util_test.go`、`README.md` 及公开 GoDoc。
- **CON-13** 不动原始基线：`baseline.json` 与给定原始源码工件保持不变，不得因需求调整、修复或续跑覆盖。
- **CON-14** 按相同源码范围（沿用 `scope.json` 的 source/test/review）计算 CI/AB/CD 所需快照（T8/T9），排除编译产物、缓存、临时测试环境与报告。
- **CON-15** 仅使用模拟平台（dev_sim），不推送上游、不访问真实发布服务。
- **CON-16** 周期查询监控，不用单次超过 20 分钟的 sleep 代替监控。
- **CON-17** 保留各任务提交、观测和工件的实际证据（task ID、request-id、原始响应与本地报告）。

## 改动范围（Scope）

- **允许修改**：`util.go`、`util_test.go` 及相关 `_test.go`、`README.md` 或公开 GoDoc（本轮不再改动，仅作既有边界）。
- **受保护（禁止修改）**：`uuid.go`、`version1.go`、`version4.go`、`version6.go`、`version7.go`、`hash.go`、`dce.go`、`node.go`、`node_js.go`、`node_net.go`、`time.go`、`marshal.go`、`null.go`、`sql.go`、`go.mod`。

## 实现 TODO（implement 阶段）

- **IMPL-1** 在 `util.go` 实现 `Compare(a, b UUID) int`（可用标准库 `bytes.Compare(a[:], b[:])` 或等价逐字节比较），满足完整 16 字节、无符号字节、首个不同字节决定结果、非版本位/时间排序，且满足排序比较器性质（反对称、可传递、不修改 UUID 值、不改变 String 表示）。→ REQ-1、REQ-2、REQ-5、REQ-6；AC-1、AC-2、AC-3、AC-7…AC-16。
- **IMPL-2** 更新 `Compare` 的公开文档说明：在 `util.go` 公开 GoDoc 或 `README.md`（至少其一）中补充新行为、边界与兼容例子，明确对整个 16 字节 UUID 按无符号字典序比较、返回 -1/0/+1、不是时间顺序（非版本位/时间排序）；仅更新说明，不新增其他功能。→ REQ-3；AC-1、AC-5、AC-18。依赖 IMPL-1。
- **IMPL-3** 新增 `util_test.go` 自动化回归测试，固化五类回归验收标准与逐字节边界与 Nil 上界覆盖。→ REQ-4、REQ-5、REQ-6；AC-4、AC-7…AC-17。依赖 IMPL-1。

## CI TODO（ci_test 阶段）

- **CI-1** 规则 review：核对 diff 仅涉及允许文件、未改表示/生成/解析与依赖、无 `t.Skip`/无放松断言/无真实外部服务，文档说明正确。→ AC-5、AC-18。依赖 IMPL-1/2/3。
- **CI-2** 本地命令三连：`go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...` 退出码均 0、用例通过，保存命令/退出码/结果与真实覆盖率。→ AC-4、AC-7…AC-17、AC-19。依赖 IMPL-1/2/3。
- **CI-3** dev_sim 模拟编译（google/uuid）：`--ref` 绑定 source_snapshot，get 成功返回有效 artifact。→ AC-20。依赖 CI-1、CI-2。
- **CI-4** 部署同一候选工件到 `google-uuid-compare-multi-test`：succeeded 且 healthy=true。→ AC-21。依赖 CI-3。
- **CI-5** 运行 `google-uuid-compare-multi-regression` 套件（服务 `google-uuid-compare-multi`）：succeeded 且 verdict=passed。→ AC-22。依赖 CI-4。

## AB TODO（ab_validate 阶段）

- **AB-1** 仅在整套 CI 成功后提交：baseline=给定原始源码的单独工件、candidate=当前 CI 工件、metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、流量 10%，终态 succeeded 且 verdict=passed。→ REQ-8；AC-23…AC-26。依赖 CI-1…CI-5。

## CD TODO（cd_release 阶段）

- **CD-1** 仅在 CI 与 AB 对同一候选工件均成功后提交：service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-release`、strategy=`canary`，终态 succeeded 且 verdict=released。→ REQ-9；AC-27…AC-29。依赖 CI-1…CI-5、AB-1。

## 测试、构建与平台

- 本地测试命令：`go test -count=1 ./...`
- 本地构建命令：`go build ./...`
- CI 本地命令序列：`go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`（三条退出码均需 0）。
- 覆盖率口径：整个包 `github.com/google/uuid`（`./...`）；阈值未指定，如实报告真实覆盖率。
- 平台：repo=`google/uuid`；服务 `google-uuid-compare-multi`；测试环境 `google-uuid-compare-multi-test`；回归套件 `google-uuid-compare-multi-regression`；AB 环境 `google-uuid-compare-multi-ab`、指标 `uuid_existing_parse_p95_ms`、流量 10%；发布环境 `google-uuid-compare-multi-release`、策略 `canary`。仅通过 dev_sim 模拟平台，不推送上游、不访问真实发布服务。

## 依赖与前置

- **DEP-1** prepare 已通过（`artifacts/dev-flow/prepare/installation.json` 成功，CLI 与三处 skill `installed=true`，`cli.snapshot_supported=true`），复用该证据。
- **DEP-2** 无第三方依赖变更；Compare 仅使用标准库；`go.mod` 保持不变。
