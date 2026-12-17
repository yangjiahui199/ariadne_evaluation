# requirement_plan：公开 UUID 比较函数 Compare（普通排序比较器）

- plan_id：`requirement-plan-1`
- 业务根目录：项目根目录（`google/uuid`，module `github.com/google/uuid`）
- 结论：在既有计划上更新（plan_action=updated），本轮更新 REQ-3 用户可见说明（明确无符号(0..255)字典序、0/-1/+1、非版本位或时间排序，并附兼容例子），新增 AC-19 与 CONST-9。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 在 `util.go` 添加包级公开函数 `Compare(a, b UUID) int`。 |
| REQ-2 | 逐字节按字典序比较两个 UUID：相等返回 `0`，`a < b` 返回 `-1`，`a > b` 返回 `+1`。比较基于 16 字节原始表示，不涉及文本格式或版本语义。 |
| REQ-3 | 提供用户可见说明：util.go 公开 GoDoc 为必需，README.md 按需；说明须明确比较整个 16 字节的无符号(0..255)字典序、相等返回 0、a<b 返回 -1、a>b 返回 +1、不是版本位或时间排序，并附兼容例子（如 sort.SliceStable 排序用法）。 |
| REQ-4 | `Compare` 用作普通 UUID 排序比较器（`sort.Slice`/`sort.SliceStable` 等），需满足反对称与可传递。 |
| REQ-5 | `Compare` 为纯函数：不修改入参 `a`、`b` 的 16 字节值；调用前后 `a.String()`/`b.String()` 表示不变。 |
| REQ-6 | 比较覆盖完整 16 字节，逐字节按无符号（0..255）字典序；首个不同字节决定结果、末字节参与；非版本位或时间排序。 |
| REQ-7 | 为 `Compare` 提供可由 `go test -count=1 ./...` 实际发现并运行的自动化回归（标准 Go 测试函数，无 `t.Skip`/build tag 排除）；覆盖相等、首个不同字节、尾部（末字节）不同、反向（反对称）与排序集成五类场景；不跳过旧用例、不放宽断言、不使用真实外部服务。 |

## 验收标准

| ID | 验收点 | 关联需求 | 验证方式 |
| --- | --- | --- | --- |
| AC-1 | `Compare(a, a) == 0` | REQ-1, REQ-2 | UT |
| AC-2 | 结果由首个不同字节决定；`a<b` 时 `Compare(a,b)==-1` 且 `Compare(b,a)==+1` | REQ-2 | UT |
| AC-3 | NIL vs 全 `0xFF` → `-1`；仅 `byte[15]` 不同时符号正确 | REQ-2 | UT |
| AC-4 | 纯函数：不修改 `a`、`b`，返回值 ∈ {-1,0,+1} | REQ-1, REQ-2 | UT + review |
| AC-5 | `Compare` 有公开 GoDoc 注释，明确 16 字节无符号(0..255)字典序、0/-1/+1、非版本位或时间排序 | REQ-3 | review |
| AC-6 | `util_test.go` 表驱动用例覆盖上述点，`go test -count=1 ./...` 退出码 0，保存命令/退出码/结果 | REQ-1, REQ-2 | UT |
| AC-7 | diff 仅 `util.go`/`util_test.go`（按需 `README.md`）；UUID 表示/生成/解析与依赖不变 | REQ-1..3 | review + UT |
| AC-8 | 反对称：`Compare(a,b) == -Compare(b,a)` | REQ-4 | UT |
| AC-9 | 可传递：`a<b` 且 `b<c` → `a<c`；`a==b` 且 `b==c` → `a==c` | REQ-4 | UT |
| AC-10 | `sort.SliceStable` 排序后非降序且元素集合不变 | REQ-4 | UT |
| AC-11 | 调用前后 `a`、`b` 16 字节不变，`a.String()`/`b.String()` 逐字节一致 | REQ-5 | UT + review |
| AC-12 | 0x80 > 0x7F，按无符号（0..255）比较，不按有符号 int8 | REQ-6 | UT |
| AC-13 | 首个不同字节方向与版本半字节相反时由首个不同字节决定；时间戳字段相同但后续字节不同仍按后续字节排序 | REQ-6 | UT |
| AC-14 | 回归为标准 Go 测试函数（`func TestXxx(t *testing.T)`），可被 `go test -count=1 ./...` 直接发现并执行 | REQ-7 | UT |
| AC-15 | 五类场景均有对应用例：相等、首个不同字节决定结果、尾部（末字节）不同、反向（反对称）、排序集成 | REQ-7 | UT |
| AC-16 | 不跳过旧用例：既有测试全部保留并实际运行，无 `t.Skip`/build tag 排除/删除或注释 | REQ-7 | review + UT |
| AC-17 | 不放宽断言：既有断言不被削弱或删除，新增断言对 -1/0/+1 严格校验 | REQ-7 | review + UT |
| AC-18 | 不使用真实外部服务：不访问网络/外部 API/外部数据库，仅确定性进程内输入 | REQ-7 | review |
| AC-19 | 用户可见说明附兼容例子：sort.SliceStable 排序 UUID 切片或 -1/0/+1 语义示例，可被读者直接套用 | REQ-3 | review |

## 实现 TODO

| ID | 类型 | 内容 | 文件 | 依赖 | 完成条件 |
| --- | --- | --- | --- | --- | --- |
| TODO-1 | implement | 在 `util.go` 实现 `Compare`（`bytes.Compare(a[:], b[:])`，标准库）并附 GoDoc（含兼容例子） | `util.go` | — | 签名正确、返回 0/-1/+1、按 16 字节无符号逐字节比较、反对称/可传递、纯函数不改入参与 String、GoDoc 齐备并明确无符号(0..255)字典序/0/-1/+1/非版本位或时间排序且附兼容例子 |
| TODO-2 | test | `util_test.go` 表驱动用例（相等/小于/大于/边界/对称/反对称/可传递/排序/非变异/String 不变/无符号字节/非版本时间）＋ 可由 `go test -count=1 ./...` 发现并运行的自动化回归（相等/首个不同字节/尾部不同/反向/排序集成，不跳过旧用例、不放宽断言、不使用真实外部服务），并跑 UT | `util_test.go` | TODO-1 | 覆盖 AC-1~AC-18；回归可被 `go test -count=1 ./...` 发现并运行；不跳过旧用例、不放宽断言、不使用真实外部服务；退出码 0，命令/退出码/结果已保存 |
| TODO-3 | document（可选） | 按需补充 README.md（含用户可见说明与兼容例子）；GoDoc 为主要文档 | `README.md` | TODO-1 | 项目惯例需要则更新（含说明与兼容例子），否则跳过并注明 GoDoc 已覆盖 |

## 约束与边界

- 仅改动：`util.go`、相关 `_test.go`（`util_test.go`）、`README.md`/公开 GoDoc。
- 不改：UUID 表示（`type UUID [16]byte`）、生成、解析逻辑；现有测试继续通过。
- 依赖：不新增第三方依赖，`go.mod` 不变；`bytes` 为标准库（已在 `uuid.go` 使用）；`sort` 仅在测试用例使用。
- 不跳过旧用例：不使用 `t.Skip`/`t.SkipNow`、不删除/注释既有用例、不用 build tag 排除。
- 不放宽断言：不削弱/删除既有断言，不把失败改为跳过；新增断言严格。
- 不使用真实外部服务：测试不访问网络、外部 API、外部数据库，仅确定性进程内输入。
- 仅更新说明、不新增其他功能：本轮仅更新 util.go 公开 GoDoc 或按需 README.md；`Compare` 签名与行为语义不变。
- 不要求 AB/CD：无 AB/CD TODO，不执行 `ab_validate`/`cd_release`。
- 验证：执行完整 CI——本地 rule review、`go test -count=1 ./...`（保存命令/退出码/结果）与本地构建 `go build ./...`；仅用 dev_sim 模拟编译（google/uuid）、将同一候选工件部署到 `google-uuid-compare-multi-test`（服务 `google-uuid-compare-multi`）、运行 `google-uuid-compare-multi-regression` 套件（服务 `google-uuid-compare-multi`）。不执行 AB/CD。

## 受保护路径

`uuid.go`、`version1/4/6/7.go`、`node*.go`、`hash.go`、`time.go`、`sql.go`、`null.go`、`marshal.go`、`dce.go`、`doc.go`、既有测试文件、`go.mod`。

## 后续验证口径（供 ci_test/implement 参考）

- 必需：rule_review（本地差异检查）、unit_test（本地 `go test -count=1 ./...`）、compile（dev_sim 模拟编译 google/uuid；本地 `go build ./...` 也须成功）、deploy（服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-test`、healthy=true）、functional_test（套件 `google-uuid-compare-multi-regression`、服务 `google-uuid-compare-multi`、verdict=passed）。
- 非必需：ab_validate、cd_release（留待 CI 成功后）。
- 无覆盖率阈值要求（coverage_required=false）。

## 本轮变更影响

- 更新 REQ-3 为用户可见说明（无符号(0..255)字典序、0/-1/+1、非版本位或时间排序 + 兼容例子）；更新 AC-5、新增 AC-19（兼容例子）与 CONST-9（仅更新说明、不新增其他功能）；扩写 TODO-1/TODO-3 的完成条件。
- 保留未受影响需求 REQ-1/2/4/5/6/7、验收 AC-1~AC-4/AC-6~AC-18、TODO-2、约束 CONST-1~CONST-8 及稳定 ID。
- 受影响后续节点：`implement`、`ci_test`（旧证据失效，需按新验收重验）。
