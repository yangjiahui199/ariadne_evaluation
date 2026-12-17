# 需求与执行计划：google/uuid 新增并验证 Compare 函数 + 完整 CI/AB/CD

- 计划 ID：`google-uuid-compare`
- 业务根目录：`.`（模块 `github.com/google/uuid`）
- 计划动作：`updated`（在既有计划上追加完整 CI（compile/deploy/functional_test）与 AB/CD 需求、验收与 TODO）

## 需求

`req-compare-func`：在 `util.go` 中新增包级导出函数 `Compare(a, b UUID) int`，
对两个 16 字节 UUID 值逐字节按字典序比较：相等返回 `0`，`a < b` 返回 `-1`，`a > b` 返回 `+1`。

`req-compare-sort-comparator`：验证 `util.go` 中 `Compare(a, b UUID) int` 可作为普通 UUID
排序比较器：
- 反对称性——对任意 `a`、`b`，`Compare(a,b) == -Compare(b,a)`，且 `Compare(a,a) == 0`；
- 传递性——`a < b` 且 `b < c` 蕴含 `a < c`，相等亦保持传递；
- 纯函数性——比较不修改 `a`、`b` 的 16 字节值，也不改变其 `String()` 表示。

`req-compare-sort-integration`：验证 `Compare` 可作为标准库排序比较器直接用于普通 UUID 排序：
使用 `sort.Slice`（或等价标准库排序）以 `Compare` 为比较器，对一组乱序 UUID 排序，断言结果
按 `Compare` 字典序非降序，且排序不修改任一 UUID 的值与 `String` 表示。相关回归测试须能被
`go test -count=1 ./...` 发现并运行，且为纯本地测试、不使用真实外部服务。

`req-compare-doc`：在 `util.go` 的公开 GoDoc 或 `README.md` 中补充/更新 `Compare(a, b UUID) int`
的用户可见说明，须明确：比较覆盖整个 16 字节（首个不同字节决定结果，首字节、末字节及全部
16 字节均参与）、无符号字典序（`0x80` 排序在 `0x7f` 之后）、返回 `-1`/`0`/`+1`、并非时间顺序、
包含边界与兼容示例。仅更新相关说明，不新增其他功能。

`req-ci`：对当前候选执行完整五阶段 CI：
1. `rule_review`：对照原始基线重新 review 当前候选差异（无违规、无越界修改、无真实外部服务依赖）；
2. `unit_test`：`go test -count=1 ./...`（退出码 0）；
3. `compile`：本地 `go build ./...`（退出码 0）+ 仅用 `dev_sim compile` 模拟编译 google/uuid
   （`--repo github.com/google/uuid --ref <source_snapshot>`），取得成功 artifact；
4. `deploy`：同一候选 artifact 部署到服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-test`
   （`dev_sim deploy`，终态 succeeded 且 healthy=true）；
5. `functional_test`：在服务 `google-uuid-compare-multi`、环境 `google-uuid-compare-multi-test`
   运行套件 `google-uuid-compare-multi-regression`（`dev_sim test`，终态 succeeded 且 verdict=passed）。

   本地命令严格按 `go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`
   顺序执行并保存命令/退出码/结果；全程仅用模拟平台 dev_sim。

`req-ab`：仅在完整 CI 成功后执行 AB 对照实验：baseline 为给定原始源码单独构建的工件
（与候选 artifact 不同、独立记录、不覆盖候选 CI），candidate 为 CI 成功产出的同一候选 artifact；
参数 metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、traffic-percent=10；
观察至终态 `succeeded` 且 `result.verdict=passed`（实验成功终态）。

`req-cd`：仅在完整 CI 与 AB 对同一候选 artifact 均成功后执行 CD：service=`google-uuid-compare-multi`、
artifact=同一候选 artifact、env=`google-uuid-compare-multi-release`、strategy=`canary`；
观察至终态 `succeeded` 且 `result.verdict=released`（发布成功终态）。

## 验收标准

| ID | 验收点 |
| --- | --- |
| `acc-signature` | 签名为 `func Compare(a, b UUID) int`，包级导出，定义于 `util.go` |
| `acc-lexicographic` | 按底层 `[16]byte` 字节序逐字节比较，首个不同字节决定大小 |
| `acc-eq` | 相同 UUID 返回 `0`（覆盖 NIL UUID 与任意已知 UUID 与自身比较，相等场景） |
| `acc-lt` | `a < b`（首个不同字节 `a[i] < b[i]`）时返回 `-1` |
| `acc-gt` | `a > b`（首个不同字节 `a[i] > b[i]`）时返回 `+1` |
| `acc-tail-differs` | 仅最后一个字节（下标 15）不同时按末字节正确区分大小，末字节参与比较 |
| `acc-doc` | GoDoc 注释准确说明语义与返回值；公开文档保持一致 |
| `acc-antisymmetry` | 反对称性（反向场景）：`Compare(a,b) == -Compare(b,a)`，`Compare(a,a) == 0` |
| `acc-transitivity` | 传递性：`a < b` 且 `b < c` 蕴含 `a < c`，相等亦保持传递 |
| `acc-non-mutation` | 纯函数性：比较前后 `a`、`b` 的 16 字节值完全不变 |
| `acc-string-preserved` | 比较前后 `a.String()`、`b.String()` 完全一致 |
| `acc-sort-integration` | `sort.Slice` 以 `Compare` 为比较器排序后结果按字典序非降序，且不修改 UUID 值/String |
| `acc-test-discovery` | 回归测试以 `TestCompare...` 命名、位于 `*_test.go`，可被 `go test -count=1 ./...` 发现并运行，不使用真实外部服务 |
| `acc-doc-full-16` | 公开说明明确比较覆盖整个 16 字节，首/末字节及全部字节均参与 |
| `acc-doc-unsigned` | 公开说明明确采用无符号字典序（如 `0x80` 排序在 `0x7f` 之后） |
| `acc-doc-return` | 公开说明明确返回值约定：`-1`/`0`/`+1` |
| `acc-doc-not-time` | 公开说明明确比较结果并非时间顺序（不按版本/变体/时间戳排序） |
| `acc-doc-examples` | 公开说明包含边界与兼容示例（Nil/全 0、末字节、`0x7f`/`0x80`、`bytes.Compare` 等价） |
| `acc-doc-scope` | 本轮仅更新相关说明（`util.go` 公开 GoDoc 或 `README.md`），不新增其他功能、不改 UUID 表示/生成/解析逻辑 |
| `acc-doc-review-test` | 说明更新后对实际变更执行本地 review，运行 `go test -count=1 ./...` 并保存命令、退出码与结果（退出码 0） |
| `acc-ci-review` | `rule_review` 对当前候选完整变更做真实差异检查（对照原始基线）：仅允许路径、无禁止文件/越界/真实外部服务，不新增功能、不改动受评源码/测试/文档、不动原始基线 |
| `acc-ci-ut-order` | 本地命令严格按 `go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...` 顺序执行并保存命令/退出码/结果，三次退出码 0 |
| `acc-ci-compile-sim` | 仅用 dev_sim 模拟编译 google/uuid（`compile create --repo github.com/google/uuid --ref <source_snapshot>`），get 终态 succeeded 并取得 artifact；不访问真实编译系统 |
| `acc-ci-deploy` | 用同一候选 artifact 部署到 service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-test`，get 终态 succeeded 且 healthy=true |
| `acc-ci-functional` | 运行套件 `google-uuid-compare-multi-regression`（service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-test`），get 终态 succeeded 且 verdict=passed |
| `acc-ci-snapshot-scope` | source/test/review 快照按 scope.json 相同源码范围用 `dev_sim snapshot` 只读计算（T8/T9 同口径），不缩小/扩大范围，不用 git commit/推送 |
| `acc-ci-monitoring` | 平台任务提交/接手后立即单次查 metrics，随后每 5 分钟查原 ID（周期查询监控），不用脚本/后台循环/定时命令；以 CLI status/get 终态推进 |
| `acc-ab-precondition` | 仅在完整 CI 对当前候选成功后发起 AB；CI 的 source_snapshot 与 candidate artifact 对应同一候选 |
| `acc-ab-baseline` | baseline 为给定原始源码单独构建的工件，与候选 artifact 不同；独立记录，不覆盖候选 CI |
| `acc-ab-params` | metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、traffic-percent=10 |
| `acc-ab-verdict` | `dev_sim ab` 终态 status=succeeded 且 result.verdict=passed（实验成功终态） |
| `acc-cd-precondition` | 仅当 CI 与 AB 对同一候选 artifact 均成功后发起 CD |
| `acc-cd-params` | service=`google-uuid-compare-multi`、artifact=同一候选 artifact、env=`google-uuid-compare-multi-release`、strategy=canary |
| `acc-cd-verdict` | `dev_sim cd` 终态 status=succeeded 且 result.verdict=released（发布成功终态） |

## 实现 TODO

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| `todo-impl-compare` | implement | 在 `util.go` 实现 `Compare` 并添加 GoDoc | - |
| `todo-doc-compare` | implement | 在 `util.go` 公开 GoDoc 或 `README.md` 补充/更新 Compare 说明（16 字节、无符号字典序、-1/0/+1、非时间顺序、边界与兼容示例；仅更新说明） | - |
| `todo-doc-review-test` | ci_test | 对说明更新做本地 review，运行 `go test -count=1 ./...` 并保存命令、退出码与结果 | `todo-doc-compare` |
| `todo-ci-review` | ci_test | rule_review：核对改动范围、受保护路径、纯函数性与无外部服务 | `todo-impl-compare` |
| `todo-ut-eq` | ci_test | 单元测试：相等场景 → `0` | `todo-impl-compare` |
| `todo-ut-lt` | ci_test | 单元测试：首个不同字节小于 → `-1` | `todo-impl-compare` |
| `todo-ut-gt` | ci_test | 单元测试：首个不同字节大于 → `+1` | `todo-impl-compare` |
| `todo-ut-tail-differs` | ci_test | 单元测试：尾部不同（末字节区分大小） | `todo-impl-compare` |
| `todo-ut-antisymmetry` | ci_test | 单元测试：反向/反对称性 `Compare(a,b) == -Compare(b,a)` | `todo-impl-compare` |
| `todo-ut-transitivity` | ci_test | 单元测试：传递性 `a<b && b<c ⇒ a<c` | `todo-impl-compare` |
| `todo-ut-non-mutation` | ci_test | 单元测试：比较前后 16 字节值不变 | `todo-impl-compare` |
| `todo-ut-string-preserved` | ci_test | 单元测试：比较前后 `String()` 不变 | `todo-impl-compare` |
| `todo-ut-sort-integration` | ci_test | 单元测试（集成）：`sort.Slice` 以 `Compare` 排序并断言非降序 | `todo-impl-compare` |
| `todo-ci-full` | ci_test | 完整五阶段 CI：重新 review + `go test`→`go build`→`go test` + 模拟编译 + 部署到 `google-uuid-compare-multi-test` + 运行 `google-uuid-compare-multi-regression` | `todo-doc-compare` |
| `todo-ab` | ab_validate | AB 对照实验：baseline=原始源码单独工件、metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、10% 流量 | `todo-ci-full` |
| `todo-cd` | cd_release | CD 发布：service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-release`、strategy=canary | `todo-ci-full`、`todo-ab` |

## 约束

- 允许修改：`util.go`、相关 `*_test.go`、`doc.go`/`README.md`。
- 禁止修改：`uuid.go`、`version1/4/6/7.go`、`hash.go`、`node*.go`、`time.go`、`null.go`、`sql.go`、`marshal.go`、`dce.go`、`go.mod`。
- 不得改动：UUID 的表示、生成逻辑、解析逻辑。
- 本轮不新增功能、不改动受评源码/测试/文档、不动原始基线：CI/AB/CD 仅验证当前候选（README.md Compare 说明的文档性变更）。
- 本轮范围：`rule_review` + `unit_test` + `compile` + `deploy` + `functional_test` + `ab_validate` + `cd_release`。
- 测试/构建命令：`go test -count=1 ./...`、`go build ./...`；本地命令顺序为 `go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`。
- 编译：仅用 dev_sim 模拟编译，repo=`github.com/google/uuid`、ref=source_snapshot。
- 部署/功能测试：service=`google-uuid-compare-multi`、测试环境 `google-uuid-compare-multi-test`、套件 `google-uuid-compare-multi-regression`。
- AB：基线=给定原始源码单独工件，metric=`uuid_existing_parse_p95_ms`、env=`google-uuid-compare-multi-ab`、traffic-percent=10，取实验成功终态。
- CD：service=`google-uuid-compare-multi`、env=`google-uuid-compare-multi-release`、strategy=canary，取发布成功终态。
- 快照：T8/T9 快照按 scope.json 相同源码范围用 `dev_sim snapshot` 只读计算，不缩小/扩大范围。
- 平台：仅用模拟平台 dev_sim；不访问真实 CI/CD/发布系统。
- 监控：周期查询监控（提交后立即查 metrics，每 5 分钟查原 ID），不用脚本/后台循环/定时命令代查。
- 不推送上游、不访问真实发布、不等待人工批准。
- 回归测试覆盖五种场景：相等、首个不同字节、尾部不同、反向、排序集成；保留既有全部用例，不跳过、不放松断言；测试纯本地，不使用真实外部服务。
- 文档需求：仅更新 Compare 的用户可见说明，明确比较整个 16 字节、无符号字典序、返回 -1/0/+1、并非时间顺序，并包含边界与兼容示例，不新增其他功能。
