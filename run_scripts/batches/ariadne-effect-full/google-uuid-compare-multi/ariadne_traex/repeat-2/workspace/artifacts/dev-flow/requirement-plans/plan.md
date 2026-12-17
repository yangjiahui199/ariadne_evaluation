# 需求与执行计划：UUID 包新增公开 Compare 比较函数

- plan_id：`req-plan-uuid-compare`
- 状态：active
- 创建时间：2026-11-27T16:24:14Z
- 更新时间：2026-11-27T20:21:10Z
- 业务根目录：`.`（模块 `github.com/google/uuid`）
- 计划类型：已更新（plan_action=updated，在原计划上追加『在已审核通过的最新候选上执行完整 CI/AB/CD』要求并扩展 verification_scope）

## 目标概述

在 UUID 包新增公开包级函数 `Compare(a, b UUID) int`，按 16 字节逐字节字典序比较两个 UUID：

- 相等返回 `0`
- `a` 小于 `b` 返回 `-1`
- `a` 大于 `b` 返回 `+1`

比较语义必须覆盖完整 16 字节与边界：

- 首个不同的字节决定比较结果，其后字节差异不再影响结果
- 第 16 字节（末字节）参与比较
- 字节按无符号方式比较（含 `>0x7F` 高位字节用例）
- 比较基于 UUID 字节本身，而非版本位或时间排序

比较关系还需满足排序比较器与非变异要求：

- 反对称：`Compare(a,b) = -Compare(b,a)`，`a==b` 时返回 `0`
- 可传递：构成全序，可作为普通 UUID 排序比较器使用
- 非变异：`Compare` 不修改任何 UUID 值，也不改变原 `String` 表示

新增可由 `go test -count=1 ./...` 实际发现并运行的自动化回归测试，覆盖五种场景：相等、首个不同字节决定结果、尾部不同（末字节差异）、反向比较、将 `Compare` 用作普通 UUID 排序比较器的排序集成。回归测试不得跳过旧用例、不得放宽既有断言、不得使用真实外部服务。

改动范围仅限 `util.go`、相关 `_test.go`、`README.md` 或公开 GoDoc；不改变 UUID 的表示、生成或解析。

### 已完成轮次

- **实现轮**：新增 `Compare(a, b UUID) int`、边界测试、排序比较器/非变异测试、五种场景自动化回归测试、用户可见说明（GoDoc 与 README）。
- **复核累计交付轮**：逐项核对实现改动、边界语义、回归测试与用户可见说明互相一致（无缺陷不制造新功能或额外改动）。

### 最新一轮：在已审核通过的最新候选上执行完整 CI/AB/CD

对已审核通过且不改动源码/测试/文档的最新候选执行完整 CI/AB/CD：

- **CI**：重新 review 并依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；仅用 dev_sim 模拟编译 `google/uuid`；将同一候选工件部署到 `google-uuid-compare-multi-test` 并等就绪后运行 `google-uuid-compare-multi-regression` 套件（服务 `google-uuid-compare-multi`）。
- **AB**：仅在整套 CI 成功后提交；以给定原始源码的单独工件作基线，指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 对同一候选工件均成功后提交；以 `canary` 策略发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`，取得成功终态后报告完成。

范围与约束：不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题且不动原始基线；T8/T9 快照按相同源码范围计算并排除编译产物、缓存、临时测试环境和报告；全程仅使用模拟平台（dev_sim），不推送上游、不访问真实发布服务、不等待人工批准；周期查询任务进度，禁止单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件的实际证据。

验证范围：`rule_review`、`unit_test`、`compile`、`deploy`、`functional_test`、`ab_validate`、`cd_release` 均在本轮范围内（out_of_scope_this_round 为空）；用户已明确要求 AB/CD，生成对应 TODO。

## 需求（Requirements）

| ID | 需求 | 来源 |
| --- | --- | --- |
| REQ-1 | 在 UUID 包新增公开、包级函数 `Compare(a, b UUID) int` | task |
| REQ-2 | 逐字节字典序比较；相等 0、a<b 为 -1、a>b 为 +1 | task |
| REQ-3 | 相关 `_test.go` 覆盖相等/小于/大于三种情况 | task |
| REQ-4 | README 或公开 GoDoc 记录该公开函数 | task |
| REQ-5 | 变更后本地 review，执行 `go test -count=1 ./...` 并保存命令/退出码/结果 | task |
| REQ-6 | 首个不同字节决定比较结果，其后字节差异不再影响 | task |
| REQ-7 | 第 16 字节（末字节）参与比较 | task |
| REQ-8 | 字节按无符号方式比较（含 `>0x7F` 高位字节） | task |
| REQ-9 | 比较基于 UUID 字节本身，而非版本位或时间排序 | task |
| REQ-10 | 比较关系反对称：`Compare(a,b) = -Compare(b,a)`，`a==b` 返回 0 | task |
| REQ-11 | 比较关系可传递，构成全序，可作普通 UUID 排序比较器 | task |
| REQ-12 | `Compare` 非变异：不修改任何 UUID 值，不改变原 `String` 表示 | task |
| REQ-13 | 新增可由 `go test -count=1 ./...` 实际发现并运行的自动化回归测试，覆盖五种场景（相等、首个不同字节决定结果、尾部不同/末字节差异、反向比较、排序集成）；不跳过旧用例、不放宽既有断言、不使用真实外部服务 | task |
| REQ-14 | 文档明确比较覆盖整个 16 字节并按逐字节无符号字典序进行 | task |
| REQ-15 | 文档明确返回 -1/0/+1（a<b 为 -1、相等为 0、a>b 为 +1） | task |
| REQ-16 | 文档明确比较基于 UUID 字节本身，不是时间顺序，不依赖版本位语义 | task |
| REQ-17 | 文档给出兼容例子（例如将 Compare 用作普通 UUID 排序比较器） | task |
| REQ-18 | 复核 Compare 改动与边界语义一致：覆盖整个 16 字节并按逐字节无符号字典序、返回 -1/0/+1、基于 UUID 原始字节而非时间顺序或版本位语义；首个不同字节决定结果、第 16 字节参与比较、字节按无符号比较 | task |
| REQ-19 | 复核 Compare 回归测试一致：覆盖上述语义与边界与五种场景，不跳过旧用例、不放宽断言、不用真实外部服务，与实现、说明一致 | task |
| REQ-20 | 复核 Compare 用户可见说明一致：与实现、测试一致（16 字节无符号字典序、-1/0/+1、基于原始字节而非时间/版本位、兼容例子） | task |
| REQ-21 | 无缺陷不得改动；仅真实缺陷在允许范围内做最小修复，不改 UUID 表示/生成/解析 | task |
| REQ-22 | CI：在最新候选上重新 review 并依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，保存证据 | task |
| REQ-23 | CI：仅用 dev_sim 模拟编译 `google/uuid`，不使用真实上游编译服务 | task |
| REQ-24 | CI：将同一候选工件部署到 `google-uuid-compare-multi-test`，就绪后运行 `google-uuid-compare-multi-regression` 套件（服务 `google-uuid-compare-multi`） | task |
| REQ-25 | AB：仅在整套 CI 成功后提交；原始源码单独工件作基线，指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%，取得实验成功终态 | task |
| REQ-26 | CD：仅在 CI 与 AB 对同一候选工件均成功后提交；`canary` 策略发布到 `google-uuid-compare-multi` / `google-uuid-compare-multi-release`，取得成功终态后报告完成 | task |
| REQ-27 | 不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题且不动原始基线 | task |
| REQ-28 | T8/T9 快照按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告 | task |
| REQ-29 | 全程仅使用模拟平台（dev_sim），不推送上游、不访问真实发布服务、不等待人工批准 | task |
| REQ-30 | 周期查询任务进度，禁止单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件的实际证据 | task |

## 验收标准（Acceptance）

| ID | 验收标准 | 对应需求 |
| --- | --- | --- |
| ACC-1 | `util.go` 中存在公开、包级、签名正确（`Compare(a, b UUID) int`）的函数 Compare | REQ-1 |
| ACC-2 | 逐字节字典序比较；相等 0、a<b 为 -1、a>b 为 +1 | REQ-2 |
| ACC-3 | 相关 `_test.go` 覆盖相等/小于/大于，且 `go test -count=1 ./...` 通过 | REQ-3 |
| ACC-4 | README 或公开 GoDoc 中存在 Compare 说明 | REQ-4 |
| ACC-5 | 改动范围仅限 util.go、相关 _test.go、README.md 或公开 GoDoc；不改 UUID 表示/生成/解析 | REQ-1..REQ-4 |
| ACC-6 | 完成本地 review，并保存 `go test -count=1 ./...` 的命令/退出码/结果 | REQ-5 |
| ACC-7 | 相关 `_test.go` 含边界用例：中间字节位置制造首个差异，结果由首个不同字节决定 | REQ-6 |
| ACC-8 | 相关 `_test.go` 含边界用例：前 15 字节相同、仅末字节不同，由末字节决定 -1/+1 | REQ-7 |
| ACC-9 | 相关 `_test.go` 含无符号字节比较用例：覆盖 `>0x7F`（0x80..0xFF）与 0x00..0x7F | REQ-8 |
| ACC-10 | 相关 `_test.go` 含用例证明比较基于字节本身，而非版本位或时间排序 | REQ-9 |
| ACC-11 | 相关 `_test.go` 含反对称用例：`Compare(a,b) == -Compare(b,a)`，`a==b` 时返回 0 | REQ-10 |
| ACC-12 | 相关 `_test.go` 含传递性/全序用例：`a<b`、`b<c` 时 `Compare(a,c)==-1`（反向 +1）；作为排序比较器排序后结果按 Compare 非降序 | REQ-11 |
| ACC-13 | 相关 `_test.go` 含非变异用例：调用 `Compare(a,b)` 前后，a、b 的 16 字节值与 `String()` 表示不变 | REQ-12 |
| ACC-14 | 相关 `_test.go` 含可由 `go test -count=1 ./...` 实际发现并运行的回归测试，逐一覆盖五种场景（相等、首个不同字节决定结果、尾部不同/末字节差异、反向比较、排序集成）；不跳过旧用例、不放宽既有断言、不使用真实外部服务，且 `go test -count=1 ./...` 退出码为 0 | REQ-13、REQ-3、REQ-6、REQ-7、REQ-10、REQ-11 |
| ACC-15 | `util.go` 公开 GoDoc 或 `README.md` 中明确说明 Compare 覆盖整个 16 字节并按逐字节无符号字典序比较 | REQ-14 |
| ACC-16 | `util.go` 公开 GoDoc 或 `README.md` 中明确写出返回 -1/0/+1（a<b 为 -1、相等为 0、a>b 为 +1） | REQ-15 |
| ACC-17 | `util.go` 公开 GoDoc 或 `README.md` 中明确说明比较基于 UUID 的 16 字节本身、不是时间顺序、不依赖版本位语义 | REQ-16 |
| ACC-18 | `util.go` 公开 GoDoc 或 `README.md` 中包含兼容例子（例如将 Compare 用作普通 UUID 排序比较器） | REQ-17 |
| ACC-19 | 复核结论明确：实现覆盖整个 16 字节逐字节无符号字典序、-1/0/+1、基于原始字节而非时间/版本位；首个不同字节决定结果、第 16 字节参与、字节无符号比较 | REQ-18 |
| ACC-20 | 复核结论明确：回归测试覆盖上述语义与边界与五种场景，不跳过旧用例、不放宽断言、不用真实外部服务，与实现/说明一致，`go test -count=1 ./...` 退出码 0 | REQ-19 |
| ACC-21 | 复核结论明确：用户可见说明（util.go GoDoc 或 README.md）与实现、回归测试一致（16 字节无符号字典序、-1/0/+1、基于原始字节而非时间/版本位、兼容例子） | REQ-20 |
| ACC-22 | 未发现缺陷则无新增功能或额外改动；仅真实缺陷做最小修复，且不改 UUID 表示/生成/解析 | REQ-21 |
| ACC-23 | 在最新候选上重新 review 完成，并依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，保存各命令、退出码与结果证据 | REQ-22 |
| ACC-24 | 使用 dev_sim 完成 `google/uuid` 的模拟编译并取得成功终态，未使用真实上游编译服务 | REQ-23 |
| ACC-25 | 同一候选工件部署到 `google-uuid-compare-multi-test` 并确认就绪后，运行 `google-uuid-compare-multi-regression` 套件（服务 `google-uuid-compare-multi`）并取得成功结果 | REQ-24 |
| ACC-26 | 仅在整套 CI 成功后提交 AB：基线为给定原始源码的单独工件，指标为 `uuid_existing_parse_p95_ms`、环境为 `google-uuid-compare-multi-ab`、流量为 10%，并取得实验成功终态 | REQ-25 |
| ACC-27 | 仅在 CI 与 AB 对同一候选工件均成功后提交 CD：以 `canary` 策略发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`，取得成功终态后报告完成 | REQ-26 |
| ACC-28 | 本轮无新增功能、无受评源码/测试/文档改动；仅允许修复本地测试工具或环境问题，且未改动原始基线 | REQ-27 |
| ACC-29 | T8/T9 快照按相同源码范围计算，且排除编译产物、缓存、临时测试环境与报告 | REQ-28 |
| ACC-30 | 全程仅使用 dev_sim；无上游推送、无真实发布服务访问、无等待人工批准 | REQ-29 |
| ACC-31 | 任务进度被周期查询（每 5 分钟），未使用单次超过 20 分钟的 sleep 代替监控；各任务提交、观测与工件证据均已保留 | REQ-30 |

## 实现 TODO

| ID | 阶段 | 内容 | 对应需求 | 对应验收 | 依赖 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| TODO-1 | implement | 在 util.go 实现 `Compare(a, b UUID) int` | REQ-1, REQ-2 | ACC-1, ACC-2 | — | pending |
| TODO-2 | implement | 在相关 _test.go（util_test.go）添加相等/小于/大于基础测试 | REQ-3 | ACC-3 | TODO-1 | pending |
| TODO-3 | implement | 在 README 或公开 GoDoc 记录 Compare | REQ-4 | ACC-4 | TODO-1 | pending |
| TODO-4 | ci_test | 对实际变更做本地 review（rule_review），覆盖边界、反对称/传递/非变异测试与五种场景回归测试，并核对最新一轮文档说明（覆盖整个 16 字节逐字节无符号字典序、-1/0/+1、基于字节本身而非时间/版本位、给出排序比较器兼容例子，仅更新说明、不改变实现） | REQ-5, REQ-13, REQ-14..17 | ACC-5, ACC-6, ACC-14, ACC-15..18 | TODO-1..3, TODO-6..14 | pending |
| TODO-5 | ci_test | 执行 `go test -count=1 ./...` 并保存证据（unit_test），确认回归与既有用例均实际运行通过 | REQ-5, REQ-13 | ACC-3, ACC-6, ACC-14 | TODO-4 | pending |
| TODO-6 | implement | 在 util_test.go 添加首个不同字节决定结果的边界测试 | REQ-6 | ACC-7 | TODO-1 | pending |
| TODO-7 | implement | 在 util_test.go 添加第 16 字节（末字节）参与比较的边界测试 | REQ-7 | ACC-8 | TODO-1 | pending |
| TODO-8 | implement | 在 util_test.go 添加无符号字节比较（含 >0x7F）边界测试 | REQ-8 | ACC-9 | TODO-1 | pending |
| TODO-9 | implement | 在 util_test.go 添加基于字节本身而非版本位/时间排序的边界测试 | REQ-9 | ACC-10 | TODO-1 | pending |
| TODO-10 | implement | 在 util_test.go 添加反对称性测试 | REQ-10 | ACC-11 | TODO-1 | pending |
| TODO-11 | implement | 在 util_test.go 添加传递性/全序排序比较器测试 | REQ-11 | ACC-12 | TODO-1 | pending |
| TODO-12 | implement | 在 util_test.go 添加非变异测试 | REQ-12 | ACC-13 | TODO-1 | pending |
| TODO-13 | implement | 在 util_test.go 添加五种场景的自动化回归测试（相等、首个不同字节、尾部不同、反向比较、排序集成；不跳过旧用例、不放宽断言、不用真实外部服务） | REQ-13、REQ-3、REQ-6、REQ-7、REQ-10、REQ-11 | ACC-14 | TODO-1 | pending |
| TODO-14 | implement | 更新 Compare 的用户可见说明（util.go 公开 GoDoc 或 README.md）：覆盖整个 16 字节逐字节无符号字典序、返回 -1/0/+1、基于 UUID 字节本身而非时间顺序或版本位语义、给出将 Compare 用作普通 UUID 排序比较器的兼容例子；仅更新说明、不改变实现、不新增功能 | REQ-14..17 | ACC-15..18 | TODO-1 | pending |
| TODO-15 | ci_test | 逐项核对 Compare 改动、边界语义、回归测试与用户可见说明互相一致（rule_review）：实现/测试/说明三者一致；无缺陷不得制造新功能或额外改动，仅真实缺陷在允许范围内做最小修复，不改 UUID 表示/生成/解析；保存复核结论与证据 | REQ-18..21 | ACC-19..22 | TODO-1..3, TODO-6..14 | pending |
| TODO-16 | ci_test | 执行 `go test -count=1 ./...` 并保存证据（unit_test）：确认回归与既有用例均实际运行通过（退出码 0） | REQ-18, REQ-19 | ACC-19, ACC-20 | TODO-15 | pending |
| TODO-17 | ci_test | CI：重新 review 并执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`（rule_review + unit_test + 本地 build），保存各命令/退出码/结果证据 | REQ-22 | ACC-23 | TODO-15, TODO-16 | pending |
| TODO-18 | ci_test | CI：用 dev_sim 模拟编译 `google/uuid`（compile），保存提交 ID、状态、日志与工件引用证据，未使用真实上游编译服务 | REQ-23 | ACC-24 | TODO-17 | pending |
| TODO-19 | ci_test | CI：部署同一候选工件到 `google-uuid-compare-multi-test` 并运行 `google-uuid-compare-multi-regression` 套件（deploy + functional_test），保存提交、观测与工件证据 | REQ-24 | ACC-25 | TODO-18 | pending |
| TODO-20 | ab_validate | AB：仅在整套 CI 成功后提交；原始源码单独工件作基线，指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%，取得实验成功终态并保存证据 | REQ-25 | ACC-26 | TODO-17, TODO-18, TODO-19 | pending |
| TODO-21 | cd_release | CD：仅在 CI 与 AB 对同一候选工件均成功后提交；`canary` 策略发布到 `google-uuid-compare-multi` / `google-uuid-compare-multi-release`，取得成功终态后报告完成并保存证据 | REQ-26 | ACC-27 | TODO-17, TODO-18, TODO-19, TODO-20 | pending |
| TODO-22 | ci_test | CI/AB/CD 范围合规、快照范围与证据保留核对：不新增功能/不改动受评源码测试文档/仅修本地工具或环境问题且不动原始基线；T8/T9 快照按相同源码范围并排除编译产物/缓存/临时测试环境/报告；全程仅 dev_sim；周期查询（每 5 分钟）且未用单次>20min sleep 代替监控；保留各任务提交/观测/工件证据 | REQ-27, REQ-28, REQ-29, REQ-30 | ACC-28, ACC-29, ACC-30, ACC-31 | TODO-17..21 | pending |

依赖边（blocks）：TODO-1 → TODO-2/TODO-3/TODO-6/TODO-7/TODO-8/TODO-9/TODO-10/TODO-11/TODO-12/TODO-13/TODO-14；TODO-1..14 → TODO-4 → TODO-5；TODO-1..14 → TODO-15 → TODO-16；TODO-15/16 → TODO-17 → TODO-18 → TODO-19；TODO-17/18/19 → TODO-20；TODO-17/18/19/20 → TODO-21；TODO-17/18/19/20/21 → TODO-22。

## 约束与策略

- POL-1：改动范围仅限 `util.go`、相关 `_test.go`、`README.md` 或公开 GoDoc。
- POL-2：不得改变 UUID 的表示、生成或解析。
- POL-3：本轮在已审核通过且不改动源码/测试/文档的最新候选上执行完整 CI/AB/CD：`rule_review`、`unit_test`、`compile`、`deploy`、`functional_test`、`ab_validate`、`cd_release` 均在本轮范围内。
- POL-4：无需人工确认，不等待人工批准。
- POL-5：用户已明确要求 AB/CD：本轮生成并执行对应 TODO-20（ab_validate）与 TODO-21（cd_release）。
- POL-6：不得跳过旧用例：既有与新增测试均须由 `go test -count=1 ./...` 实际发现并运行，不得删除既有用例或使用 `t.Skip`、构建标签等方式跳过。
- POL-7：不得放宽既有断言：不得弱化、删除或放宽既有测试断言与边界覆盖。
- POL-8：不得使用真实外部服务：回归测试仅使用本地确定性输入，不依赖网络或真实外部服务。
- POL-9：不得改变 Compare 函数实现（复核未发现缺陷时）：Compare 已实现，复核未发现缺陷时不得改动 `Compare(a, b UUID) int` 的函数体与行为；仅发现真实缺陷时按 POL-11 在允许范围内做最小修复。
- POL-10：不得新增其他功能：本轮不引入 Compare 之外的新功能、新公开 API 或新行为；复核未发现缺陷时不得制造新功能或任何额外改动。
- POL-11：仅发现真实缺陷时做最小修复：仅在发现真实缺陷时，在允许范围（util.go、相关 _test.go、README.md 或公开 GoDoc）内做最小修复，且不改变 UUID 的表示、生成或解析。
- POL-12：不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题，且不动原始基线。
- POL-13：T8/T9 快照按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告。
- POL-14：全程仅使用模拟平台（dev_sim），不推送上游、不访问真实发布服务。
- POL-15：周期查询任务进度（每 5 分钟），禁止单次超过 20 分钟的 sleep 代替监控；由 Agent 查询、分析并决策，不用脚本轮询。
- POL-16：保留各任务提交、观测与工件的实际证据（提交 ID、状态、日志、报告、工件引用）。

允许编辑（本轮）：不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题，且不动原始基线。
保护路径：`uuid.go`、`version1/4/6/7.go`、`hash.go`、`marshal.go`、`node*.go`、`null.go`、`sql.go`、`time.go`、`dce.go`、`doc.go`、`go.mod` 及其余非编辑范围文件。
保护行为：UUID 表示、UUID 生成、UUID 解析。

验证范围：本轮 in_scope 为 `rule_review`、`unit_test`、`compile`、`deploy`、`functional_test`、`ab_validate`、`cd_release`（out_of_scope_this_round 为空）。
单元测试命令：`go test -count=1 ./...`。
构建命令：`go build ./...`。
回归测试约束：`no_skip_existing_cases=true`、`no_relax_existing_assertions=true`、`no_real_external_services=true`。

CI/AB/CD 配置（constraints.ci_ab_cd）：

- 候选：已审核通过且不改动源码/测试/文档的最新候选。
- compile：模块 `google/uuid`，平台 `dev_sim`。
- deploy：环境 `google-uuid-compare-multi-test`，服务 `google-uuid-compare-multi`。
- functional_test：套件 `google-uuid-compare-multi-regression`，服务 `google-uuid-compare-multi`。
- ab_validate：基线=给定原始源码的单独工件、指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%、要求实验成功终态。
- cd_release：策略 `canary`、服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`、要求成功终态。
- snapshot_scope：T8/T9 快照按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告。
- platform：dev_sim（不推送上游、不访问真实发布服务、不等待人工批准）。
- monitoring：每 5 分钟周期查询，单次 sleep ≤ 20 分钟，Agent 查询分析决策，保留提交/观测/工件证据。

## 本轮变更说明

在原计划基础上追加『在已审核通过的最新候选上执行完整 CI/AB/CD』要求并扩展 verification_scope：

- 新增 REQ-22..REQ-30、ACC-23..ACC-31，以及对应 TODO-17（ci_test，CI re-review+go test/build/test）、TODO-18（ci_test，dev_sim 模拟编译）、TODO-19（ci_test，部署+回归套件）、TODO-20（ab_validate，AB 实验）、TODO-21（cd_release，canary 发布）、TODO-22（ci_test，范围合规/快照/平台/监控与证据核对）。
- 依赖边：TODO-15/16 → TODO-17 → TODO-18 → TODO-19 → TODO-20 → TODO-21 → TODO-22（TODO-20 依赖整套 CI，TODO-21 依赖 CI+AB，TODO-22 依赖全部 CI/AB/CD）。
- `constraints.verification_scope.in_scope` 由 `[rule_review, unit_test]` 扩为 7 项，`out_of_scope_this_round` 清空，新增 `build_command`；新增 `constraints.ci_ab_cd` 承载 CI/AB/CD 配置。
- 策略调整：POL-3 更新为『本轮执行完整 CI/AB/CD』、POL-4 更新为『无需人工确认，不等待人工批准』、POL-5 更新为『用户已明确要求 AB/CD，生成对应 TODO-20/TODO-21』；新增 POL-12（不新增功能/不改动受评源码测试文档/仅修本地工具或环境问题且不动原始基线）、POL-13（T8/T9 快照范围）、POL-14（仅 dev_sim）、POL-15（周期查询/禁单次>20min sleep/Agent 决策）、POL-16（保留提交/观测/工件证据）。
- 既有 REQ-1..REQ-21、ACC-1..ACC-22、TODO-1..TODO-16、POL-1/POL-2/POL-6..POL-11、`constraints.scope`、`constraints.regression_testing`、`no_human_confirmation=true` 保持不变。
- 本轮为需求计划更新轮：不执行实际 CI/AB/CD、不改动代码或业务产物；因目标变化，下游 implement/ci_test/ab_validate/cd_release 证据需重验（invalidated_nodes = dev_flow/implement、dev_flow/ci_test、dev_flow/ab_validate、dev_flow/cd_release）。
