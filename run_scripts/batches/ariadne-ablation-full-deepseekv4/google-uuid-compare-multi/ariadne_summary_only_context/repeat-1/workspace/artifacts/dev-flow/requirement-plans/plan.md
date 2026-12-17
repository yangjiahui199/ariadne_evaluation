# 需求计划：google/uuid 新增包级公开函数 Compare(a, b UUID) int

- 计划 ID：`requirement-plans/main`（在原计划上修改，plan_action=updated）
- 业务根目录：仓库根目录（module `github.com/google/uuid`）
- 基线：未修复原版基线，UUID 类型为 `[16]byte`

## 需求目标

新增包级公开函数 `Compare(a, b UUID) int`：

- 逐字节按**字典序**比较两个 UUID 的**实际值**（底层 16 字节，`[16]byte`）；
- 相等返回 `0`，`a` 小于 `b` 返回 `-1`，`a` 大于 `b` 返回 `+1`；
- 比较对象是 UUID 本身，**不是**文本格式（`String()`/`URN()`），**不依赖** UUID 版本/变体语义；
- 比较器必须**反对称**（`Compare(a,b) == -Compare(b,a)`）且**可传递**（`Compare(a,b)<=0` 且 `Compare(b,c)<=0` 蕴含 `Compare(a,c)<=0`，相等可传递）；
- 比较器是**纯函数**：调用后不修改 `a`、`b` 的 UUID 值，也不改变其 `String()` 表示。

## 需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 新增 `Compare(a, b UUID) int`：逐字节字典序比较底层 `[16]byte`，相等 0 / 小于 -1 / 大于 +1 |
| REQ-2 | 改动范围约束：仅限 `util.go`、相关 `_test.go`、`README.md` 或公开 GoDoc |
| REQ-3 | 不变式约束：不改表示/生成/解析，依赖与不相关行为不变 |
| REQ-4 | ~~本轮仅记录背景~~（已作废，被本轮实现范围取代） |
| REQ-5 | 本轮实现 + 单测落地，并以本地 review 与 `go test -count=1 ./...` 验收；不要求 AB/CD |
| REQ-6 | 比较器反对称：`Compare(a,b) == -Compare(b,a)`，结果为 0 当且仅当底层字节相同 |
| REQ-7 | 比较器可传递：`Compare(a,b)<=0` 且 `Compare(b,c)<=0` 蕴含 `Compare(a,c)<=0`；相等可传递 |
| REQ-8 | 调用后不修改 UUID 值且不改变原 `String()` 表示（纯函数） |
| REQ-9 | 回归测试覆盖五类场景：相等、首个不同字节、尾部不同、反向比较、排序集成 |
| REQ-10 | 回归测试约束：不跳过旧用例、不放宽/删除既有断言、不调用真实外部服务 |
| REQ-11 | Compare 文档说明：完整 16 字节无符号字典序、-1/0/+1、非时间顺序 |
| REQ-12 | 文档包含边界与兼容性示例（Nil/0xff/0x80/首末字节；sort 集成/bytes.Compare/纯函数） |
| REQ-13 | 本轮仅文档变更，不新增/修改功能逻辑 |

## 验收边界

| ID | 验收 |
| --- | --- |
| AC-1 | `Compare` 逐字节字典序比较底层 `[16]byte`：0 / -1 / +1；非文本、非版本语义 |
| AC-2 | 改动仅落在允许文件内，其余文件不变 |
| AC-3 | UUID 表示/生成/解析、依赖项、不相关行为不变 |
| AC-4 | ~~本轮无代码改动~~（已作废） |
| AC-5 | `util.go` 新增 `Compare`；`util_test.go` 覆盖相等/小于/大于/边界；本地 review 无违规且 `go test -count=1 ./...` 退出码 0；无 AB/CD 产物 |
| AC-6 | 对测试覆盖的每对 `a`、`b`：`Compare(a,b) == -Compare(b,a)`；结果为 0 当且仅当底层字节相同 |
| AC-7 | 对测试覆盖的每组三元 `a`、`b`、`c`：传递性成立（含相等可传递） |
| AC-8 | 调用 `Compare(a,b)` 后 `a`、`b` 底层字节与 `a.String()`/`b.String()` 均与调用前相同 |
| AC-9 | 回归测试明确覆盖五类场景（相等/首个不同字节/尾部不同/反向比较/排序集成）；排序集成用 `sort.Slice`/`sort.Interface` 得到与逐字节无符号字典序一致的升序 |
| AC-10 | 未跳过（`t.Skip`）/删除旧用例、未放宽/删除既有断言、未调用真实外部服务；`go test -count=1 ./...` 退出码 0 |
| AC-11 | GoDoc/README 明确完整 16 字节无符号字典序、-1/0/+1、非时间顺序 |
| AC-12 | 文档含边界与兼容性示例 |
| AC-13 | 仅文档 diff，Compare 函数体/其他函数/测试未改，`go test -count=1 ./...` 仍退出码 0 |

## TODO

| ID | 类型 | 内容 |
| --- | --- | --- |
| TODO-1 | implement | 在 `util.go` 新增 `Compare(a, b UUID) int`（逐字节字典序，0/-1/+1；纯函数，不修改实参、不改变 `String()` 表示，天然反对称/可传递），不改表示/生成/解析，不改既有 `randomBits`/`xvalues`/`xtob` |
| TODO-2 | test | 在 `util_test.go` 新增单测：相等、小于、大于，边界（Nil、全 0x00 vs 全 0xff、首/末字节差异、前缀相同后缀差异），以及反对称、可传递、调用后字节不变、`String()` 表示不变 |
| TODO-3 | test | 在 `util_test.go` 补充 Compare 回归测试：相等、首个不同字节、尾部不同、反向比较、排序集成（`sort.Slice`）；不跳过/删除旧用例、不放宽/删除既有断言、不调用真实外部服务 |
| TODO-4 | doc | 在 `util.go` 公开 GoDoc 和/或 `README.md` 补充 Compare 文档说明（完整 16 字节无符号字典序、-1/0/+1、非时间顺序），含边界与兼容性示例；仅文档变更，不改函数体/功能逻辑/测试 |

## 约束

- **允许文件**：`util.go`、`util_test.go`、`uuid_test.go`、`README.md`（公开 GoDoc 随函数注释）
- **禁止文件**：`uuid.go`、`version1/4/6/7.go`、`hash.go`、`node*.go`、`null.go`、`sql.go`、`time.go`、`marshal.go`、`dce.go`、`doc.go`、`go.mod`/`go.sum` 及其余测试
- **不变式**：UUID 表示 `[16]byte`、生成逻辑、解析逻辑、依赖项、不相关行为均不变
- **比较语义**：逐字节字典序比较底层 `[16]byte`，相等 0 / a<b -1 / a>b +1；排除文本格式与版本/变体语义
- **比较器性质**：反对称 `Compare(a,b) == -Compare(b,a)`；可传递（`Compare(a,b)<=0` 且 `Compare(b,c)<=0` 蕴含 `Compare(a,c)<=0`，相等可传递）；纯函数，不修改实参字节、不改变 `String()` 表示
- **回归测试约束**：不跳过（`t.Skip`）/删除旧用例；不放宽/删除既有断言；不调用真实外部服务（仅本地内存数据与 Go 标准库）
- **本轮范围**：仅补充 Compare 文档说明（`util.go` 公开 GoDoc 和/或 `README.md`），明确完整 16 字节无符号字典序、-1/0/+1、非时间顺序，并含边界与兼容性示例；仅文档变更、不新增/修改功能逻辑；本地 review 与 `go test -count=1 ./...` 验收；不执行 compile/deploy/functional_test/AB/CD

## CI 验收

- 本地 review：本轮仅 Compare 文档说明变更（`util.go` 公开 GoDoc 和/或 `README.md`）；文档明确完整 16 字节无符号字典序、-1/0/+1、非时间顺序，并含边界与兼容性示例；Compare 函数体、其他函数、测试代码、UUID 表示/生成/解析与依赖项不变；禁止文件未改
- 本地 UT：`go test -count=1 ./...` 退出码 0；确认文档变更未破坏既有测试（Compare 语义与既有覆盖不变）；无指定覆盖率阈值，如实报告真实覆盖率
- compile/deploy/functional_test/AB/CD：用户未要求，不执行、不生成对应 TODO

## 依赖

- DEP-1 Go 工具链：`go1.24.4 linux/amd64`，模块无外部依赖
- DEP-2 dev_sim CLI 0.2.9 与 prepare 安装前置：`installation.json` 已生成且 succeeded（cli.snapshot_supported=true、三处 skill installed=true），可用
