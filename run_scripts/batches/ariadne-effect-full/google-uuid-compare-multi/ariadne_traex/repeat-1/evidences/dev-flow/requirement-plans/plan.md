# 需求与执行计划：google/uuid 公开 UUID 比较函数

- 计划 ID：`google-uuid-compare`
- 计划动作：修改（`updated`）
- 模块：`github.com/google/uuid`（Go）
- 业务根目录：`.`（项目根目录）
- 创建时间：2026-11-27T16:02:58Z
- 更新时间：2026-11-27T21:30:20Z

## 目标概述

为 google/uuid 新增包级公开函数 `Compare(a, b UUID) int`：对两个 UUID 逐字节按字典序比较，相等返回 `0`，`a` 小于 `b` 返回 `-1`，`a` 大于 `b` 返回 `+1`。调用方用于索引与排序，因此按 16 字节原始字节序列比较，而非比较文本格式，也不依赖 UUID 版本语义。

单元测试在此基础上进一步覆盖完整 16 字节逐字节字典序边界：

1. 仅首个字节不同即决定比较结果，并正确反映 `0`/`-1`/`+1`；
2. 仅末字节（第 16 字节）不同时该字节参与比较并正确反映差异；
3. 比较按字节无符号值进行（含高位字节 `0x80` 及以上用例）；
4. 明确语义不基于 UUID 版本位或时间排序。

此外，将 `Compare` 作为普通 UUID 排序比较器验证以下性质：

5. **反对称性**：对任意 `a`、`b`，`Compare(a, b)` 与 `Compare(b, a)` 符号相反；相等时两者均为 `0`；
6. **可传递性**：若 `Compare(a, b) < 0` 且 `Compare(b, c) < 0`，则 `Compare(a, c) < 0`，形成一致排序；
7. 比较过程不修改任何 UUID 值；
8. 不改变原 `String()` 表示。

此外，为 `Compare(a, b UUID) int` 补充可由 `go test -count=1 ./...` 直接发现并运行的自动化回归，明确覆盖五类场景：

9. 相等（返回 `0`）；
10. 首个不同字节即决定结果；
11. 尾部不同（末字节参与比较）；
12. 反向比较（交换 `a`、`b` 得到相反结果）；
13. 排序集成（将 `Compare` 用作普通 UUID 排序的比较器）。

这些回归不得跳过既有用例、不得放松既有断言、不得引入真实外部服务。

此外，在 `util.go` 公开 GoDoc 或 `README.md` 中为 `Compare` 补充用户可见说明：包含新行为、边界与兼容例子，明确完整 16 字节逐字节无符号字典序、结果 -1/0/+1 对应关系、不是时间顺序（不基于 UUID 版本位或时间排序），且仅限说明文档、不新增其他功能。

在上述已通过本地验收且相互一致的候选上，执行完整 **CI、AB、CD**：

- **CI**：`rule_review` + 依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；仅使用 `dev_sim` 对 `google/uuid` 做模拟编译；将同一候选工件部署到环境 `google-uuid-compare-multi-test`，就绪后运行套件 `google-uuid-compare-multi-regression`（服务 `google-uuid-compare-multi`），取得 CI 成功终态（五阶段全部通过且 artifact 对齐）。
- **AB**：仅在本轮同一候选整套 CI 成功后，以给定原始源码的单独工件为基线，指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 对同一候选工件均成功后，以策略 `canary` 将该工件发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`，取得发布成功终态后再报告完成。

本轮不新增功能、不改动受评源码/测试/文档，仅允许修复本地测试工具或环境问题且不动原始基线；按相同源码范围计算 T8/T9 快照并排除编译产物、缓存、临时测试环境与报告；全程仅使用模拟平台、不推送上游、不访问真实发布服务、不等待人工批准，周期查询监控且无单次超过 20 分钟的 sleep，并保留各任务提交、观测与工件的证据。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 新增包级公开函数 `Compare(a, b UUID) int`：逐字节字典序比较，相等 0、a<b 为 -1、a>b 为 +1。 |
| REQ-2 | 比较原始 16 字节 UUID 数组，不比较文本格式，不依赖版本语义。 |
| REQ-3 | 单元测试覆盖相等(0)/小于(-1)/大于(+1)三种语义。 |
| REQ-4 | 改动仅限 `util.go`、相关 `_test.go` 与 `README.md` 或公开 GoDoc；不改 UUID 表示/生成/解析；保持依赖与不相关行为不变。 |
| REQ-5 | 完成后做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码与结果。 |
| REQ-6 | 单元测试覆盖完整 16 字节逐字节字典序与边界：仅首字节不同即决定结果、仅末字节参与比较、按无符号字节比较（含 0x80 及以上）、语义不基于版本位或时间排序。 |
| REQ-7 | 作为普通 UUID 排序比较器满足反对称性：`Compare(a,b)` 与 `Compare(b,a)` 符号相反，相等时均为 0。 |
| REQ-8 | 作为普通 UUID 排序比较器满足可传递性：若 `Compare(a,b)<0` 且 `Compare(b,c)<0`，则 `Compare(a,c)<0`。 |
| REQ-9 | 比较过程不修改任何 UUID 值（16 字节数组保持不变）。 |
| REQ-10 | 不改变原 `String()` 表示。 |
| REQ-11 | 新增可由 `go test -count=1 ./...` 直接发现并运行的自动化回归，覆盖五类场景：相等（返回 0）、首个不同字节即决定结果、尾部不同（末字节参与）、反向比较（交换 a、b 得到相反结果）、排序集成（Compare 作为普通 UUID 排序比较器）。 |
| REQ-12 | 回归不跳过既有用例、不放松断言、不引入真实外部服务。 |
| REQ-13 | 在 `util.go` 公开 GoDoc 或 `README.md` 补充 `Compare` 的用户可见说明：包含新行为、边界与兼容例子，明确完整 16 字节逐字节无符号字典序、结果 -1/0/+1 对应关系、不是时间顺序（不基于版本位或时间排序）；改动仅限说明文档，不新增其他功能。 |
| REQ-14 | 对已验收候选执行完整 CI：`rule_review` + 依次 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；仅用 dev_sim 对 google/uuid 模拟编译；将同一候选工件部署到 `google-uuid-compare-multi-test`，就绪后运行 `google-uuid-compare-multi-regression`（服务 `google-uuid-compare-multi`），取得 CI 成功终态（五阶段通过 + artifact 对齐）。 |
| REQ-15 | 仅在本轮同一候选整套 CI 成功后执行 AB：以给定原始源码的单独工件为基线、候选为本轮已通过 CI 的同一工件（二者不同）；指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%，取得实验成功终态（verdict=passed）。 |
| REQ-16 | 仅在 CI 与 AB 对同一候选工件均成功后执行 CD：以策略 `canary` 发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`，取得发布成功终态（verdict=released）后再报告完成。 |

## 验收点

| ID | 验收 | 映射需求 | 映射 TODO |
| --- | --- | --- | --- |
| ACC-1 | `util.go` 中 `Compare(a, b UUID) int` 公开导出，签名与语义正确，带公开 GoDoc 注释。 | REQ-1, REQ-2 | TODO-1 |
| ACC-2 | 相等返回 0、a<b 返回 -1、a>b 返回 +1。 | REQ-1, REQ-2 | TODO-1, TODO-2 |
| ACC-3 | `util_test.go` 覆盖三种语义，`go test -count=1 ./...` 退出码 0。 | REQ-3 | TODO-2, TODO-4 |
| ACC-4 | 本地 review 确认仅改 util.go/util_test.go（及可选 README/doc.go），未改表示/生成/解析，依赖不变。 | REQ-4 | TODO-1, TODO-2, TODO-3 |
| ACC-5 | 保存 go test 命令、退出码与结果，本地 review 记录同步保存。 | REQ-5 | TODO-3, TODO-4 |
| ACC-6 | 仅首个字节不同（其余 15 字节相同）时 Compare 在该字节决定结果，分别反映 -1/+1。 | REQ-1, REQ-2, REQ-6 | TODO-2 |
| ACC-7 | 仅第 16 字节不同时该字节参与比较，结果正确反映差异（-1/+1）。 | REQ-2, REQ-6 | TODO-2 |
| ACC-8 | 按无符号字节值比较，含高位字节 0x80 及以上用例，结果与无符号字典序一致。 | REQ-2, REQ-6 | TODO-2 |
| ACC-9 | 测试与语义说明明确比较由原始 16 字节字典序决定，不基于版本位或时间排序。 | REQ-2, REQ-6 | TODO-2 |
| ACC-10 | 用例验证反对称性：`Compare(a,b)` 与 `Compare(b,a)` 符号相反，相等时均为 0。 | REQ-1, REQ-7 | TODO-2 |
| ACC-11 | 用例验证可传递性：`Compare(a,b)<0` 且 `Compare(b,c)<0` 推出 `Compare(a,c)<0`。 | REQ-1, REQ-8 | TODO-2 |
| ACC-12 | 调用 Compare 前后 a、b 的 16 字节数组完全一致，无任何字节被修改。 | REQ-9 | TODO-2 |
| ACC-13 | 调用 Compare 前后 `a.String()`、`b.String()` 输出保持一致。 | REQ-10 | TODO-2 |
| ACC-14 | `util_test.go` 存在可由 `go test -count=1 ./...` 直接发现并运行的相等回归用例，相同 UUID 返回 0。 | REQ-1, REQ-3, REQ-11 | TODO-2, TODO-4 |
| ACC-15 | 回归用例：仅首个字节不同时 Compare 在该字节即决定结果（-1/+1）。 | REQ-6, REQ-11 | TODO-2, TODO-4 |
| ACC-16 | 回归用例：仅末字节（第 16 字节）不同时该字节参与比较（-1/+1）。 | REQ-6, REQ-11 | TODO-2, TODO-4 |
| ACC-17 | 回归用例：反向比较（交换 a、b）得到相反结果，相等时均为 0。 | REQ-7, REQ-11 | TODO-2, TODO-4 |
| ACC-18 | 回归用例：将 Compare 用作排序比较器对 UUID 切片排序，结果按全序升序。 | REQ-7, REQ-8, REQ-11 | TODO-2, TODO-4 |
| ACC-19 | 回归与既有用例均未被跳过、断言未被放松、未引入真实外部服务。 | REQ-12 | TODO-2, TODO-3, TODO-4 |
| ACC-20 | `util.go` 公开 GoDoc 或 `README.md` 中补有用户可见说明（新行为、边界、兼容例子，明确 16 字节无符号字典序、-1/0/+1、不是时间顺序）。 | REQ-1, REQ-2, REQ-13 | TODO-5, TODO-3 |
| ACC-21 | 本地 review 确认说明文档改动仅限 `util.go` 公开 GoDoc 或 `README.md`，未新增功能、未改表示/生成/解析、依赖不变。 | REQ-4, REQ-13 | TODO-5, TODO-3 |
| ACC-22 | CI 以 `rule_review` 为首个子阶段，按允许范围与不变性做真实差异检查并判定通过。 | REQ-4, REQ-14 | TODO-3 |
| ACC-23 | 依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，退出码均为 0，保存命令/退出码/结果。 | REQ-14 | TODO-6 |
| ACC-24 | 仅用 dev_sim 对 google/uuid 模拟编译（ref=当前 source_snapshot），成功 get 返回候选工件。 | REQ-14 | TODO-6 |
| ACC-25 | 同一候选工件部署到 `google-uuid-compare-multi-test` 成功且 healthy=true，artifact/service/env 一致。 | REQ-14 | TODO-6 |
| ACC-26 | `google-uuid-compare-multi-regression` 套件 verdict=passed，CI 五阶段全部 passed 且 artifact 对齐，取得 CI 成功终态。 | REQ-14 | TODO-6 |
| ACC-27 | AB 仅在整套 CI 成功后提交：基线为给定原始源码的独立编译工件，候选为本轮 CI 工件，二者不同。 | REQ-15 | TODO-7 |
| ACC-28 | AB 指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%，真实 get 显示 succeeded 且 verdict=passed。 | REQ-15 | TODO-7 |
| ACC-29 | CD 仅在 CI 与 AB 对同一候选工件均成功后提交，发布工件与该候选一致，前置证据有效。 | REQ-16 | TODO-8 |
| ACC-30 | 以策略 `canary` 发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`，真实 get 显示 succeeded 且 verdict=released，随后再报告完成。 | REQ-16 | TODO-8 |

## 执行 TODO

| ID | 阶段 | 内容 | 依赖 | 状态 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | 在 `util.go` 实现 `Compare(a, b UUID) int`（含公开 GoDoc）。 | — | pending |
| TODO-2 | implement | 新增 `util_test.go`，覆盖相等/小于/大于（0/-1/+1）、四类 16 字节边界（首字节、末字节、无符号高位字节、非版本/时间排序）、四类排序比较器性质（反对称、可传递、不修改 UUID 值、不改变 String() 表示），并补可由 `go test -count=1 ./...` 直接发现并运行的五类回归场景（相等、首个不同字节、尾部不同、反向比较、排序集成），不跳过、不放松断言、不引入真实外部服务。 | TODO-1 | pending |
| TODO-3 | ci_test | 对实际变更做本地规则 review（CI 首个子阶段 rule_review），确认范围、不变性、说明文档改动仅限文档且未新增功能，且回归未跳过既有用例、未放松断言、未引入真实外部服务。 | TODO-1, TODO-2, TODO-5 | pending |
| TODO-4 | ci_test | 执行 `go test -count=1 ./...`，保存命令、退出码与结果，确认五类回归场景被直接发现并运行通过。 | TODO-3 | pending |
| TODO-5 | implement | 在 `util.go` 公开 GoDoc 或 `README.md` 补充 `Compare` 的用户可见说明（新行为、边界、兼容例子，明确 16 字节无符号字典序、-1/0/+1、不是时间顺序），仅改文档、不新增功能。 | TODO-1 | pending |
| TODO-6 | ci_test | 执行 CI 的 compile/deploy/functional_test 平台阶段：依次 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；仅用 dev_sim 对 google/uuid 模拟编译产出候选工件；部署到 `google-uuid-compare-multi-test`；运行 `google-uuid-compare-multi-regression` 套件并取得 CI 成功终态。 | TODO-4 | pending |
| TODO-7 | ab_validate | 对同一候选执行 AB：基线为给定原始源码的独立编译工件，候选为本轮 CI 工件；指标 `uuid_existing_parse_p95_ms`、环境 `google-uuid-compare-multi-ab`、流量 10%，取得实验成功终态。 | TODO-6 | pending |
| TODO-8 | cd_release | 对同一候选执行 CD：以策略 `canary` 发布到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-release`，取得发布成功终态后报告完成。 | TODO-6, TODO-7 | pending |

依赖图：TODO-1 → TODO-2 → TODO-3 → TODO-4 → TODO-6 → TODO-7 → TODO-8（TODO-3 同时依赖 TODO-1 与 TODO-5；TODO-5 依赖 TODO-1；TODO-8 同时依赖 TODO-6 与 TODO-7）。

## 边界与约束

- **允许修改**：`util.go`、`util_test.go`、`README.md`、`doc.go`（`Compare` 的用户可见说明为必需交付，落在 `util.go` 公开 GoDoc 或 `README.md`，内容需含新行为、边界与兼容例子，并明确完整 16 字节逐字节无符号字典序、结果 -1/0/+1、不是时间顺序；`doc.go` 改动仍可选，非必需）。
- **禁止修改**：UUID 表示（`[16]byte` 定义）、生成（`New`、版本函数、随机池）、解析（`Parse`/`ParseBytes`/`Validate` 等），以及所有其他源文件与既有测试（`uuid.go`、`version*.go`、`node*.go`、`marshal.go`、`sql.go`、`time.go`、`hash.go`、`dce.go`、`null.go`、既有 `*_test.go`、`go.mod` 等）。
- **依赖不变**：`go.mod` 不新增/移除/升级依赖。
- **执行阶段**：`rule_review → unit_test → compile → deploy → functional_test → ab → cd`；AB 仅在 CI 成功后、CD 仅在 CI 与 AB 均成功后执行。
- **本轮范围**：本轮不新增功能、不改动受评源码/测试/文档，仅允许修复本地测试工具或环境问题，且不动原始基线。
- **模拟平台边界**：全程仅使用 `dev_sim` 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。
- **快照与排除**：按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境与报告；对确认相同的源码使用相同 `source_snapshot`。
- **平台监控与证据**：周期查询监控平台任务，单次 sleep 不超过 20 分钟；保留各任务提交、观测与工件的实际证据。
- **回归红线**：新增回归不得通过 `t.Skip` 等方式跳过既有用例、不得放宽既有断言、不得引入真实外部服务（网络、数据库、外部进程等）。

## 验证命令

```sh
go test -count=1 ./...
go build ./...
go test -count=1 ./...
```

要求本地命令退出码均为 `0`，并保存命令、退出码与结果；CI 平台阶段（compile/deploy/functional_test）与 AB、CD 按上述参数取得相应成功终态。

## 说明

- 本计划为在原计划上的多次修改（`plan_action = updated`）：在 REQ-1..REQ-6 与 ACC-1..ACC-9 基础上，先后新增 REQ-7..REQ-10（排序比较器性质）与 ACC-10..ACC-13；随后新增 REQ-11（五类自动化回归）与 REQ-12（不跳过/不放松/无外部服务），新增 ACC-14..ACC-19 与 CON-5，扩展 TODO-2 并在 TODO-3/TODO-4 承接相应验收；随后新增 REQ-13（用户可见说明文档）与 ACC-20/ACC-21，新增 TODO-5 并扩展 TODO-3，更新 doc_policy。
- 本次（seq-9）将执行目标扩展到在已验收候选上完成 CI/AB/CD：新增 REQ-14（完整 CI）、REQ-15（AB 对照实验）、REQ-16（CD 模拟发布），新增 ACC-22..ACC-30，新增 TODO-6（ci_test 的 compile/deploy/functional_test 平台阶段）、TODO-7（ab_validate）、TODO-8（cd_release）；将 business 的 `compile/deploy/functional_test/ab/cd` 从 prohibited_stages 调整为 required_stages（prohibited_stages 置空），并补充 compile/deploy/functional_test/ab/cd 的目标参数；更新 CON-4 为「执行阶段与模拟平台边界」（不再禁止超出 review/UT），新增 CON-6（本轮不改受评源码/测试/文档）、CON-7（T8/T9 快照范围与排除）、CON-8（平台监控与证据）；同步放宽 REQ-5/ACC-5（移除「禁止超出阶段」表述，保留本地 review 与 go test 验收）。
- 保留 REQ-1..REQ-13、ACC-1..ACC-21、TODO-1..TODO-5、CON-1..CON-3、CON-5 及全部既有边界（允许范围、不改表示/生成/解析、依赖不变、回归红线）不变；比较语义仍为完整 16 字节逐字节无符号字典序、不基于版本位或时间排序。
- 本轮不新增功能、不改动受评源码/测试/文档，因此 implement 已有证据仍有效；`invalidated_nodes = ["dev_flow/ci_test", "dev_flow/ab_validate", "dev_flow/cd_release"]`（CI 需按新阶段补齐 compile/deploy/functional_test，AB/CD 为本次新启用且需执行）。
