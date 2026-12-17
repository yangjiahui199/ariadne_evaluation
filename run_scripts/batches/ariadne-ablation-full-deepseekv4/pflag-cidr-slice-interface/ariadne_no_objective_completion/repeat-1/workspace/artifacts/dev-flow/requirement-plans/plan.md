# 需求与执行计划：让 CIDR 切片旗标实现通用 SliceValue

- plan_id: `pflag-cidr-slice-interface`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/pflag-cidr-slice-interface/ariadne_no_objective_completion/repeat-1/workspace`
- 模块路径：`github.com/spf13/pflag`
- 基线：当前给定未修改上游源码（commit `b5c287ee` "Benchmark baseline"），go1.24.4；`go build ./...`、`go test -count=1 ./...`、`go test -count=1 -run 'IPNet' .` 当前均通过。

## 一、需求（R1–R9）

| ID | 需求 | 来源 |
| --- | --- | --- |
| R1 | 通过现有 `IPNetSliceVar` 注册后，旗标 `Value` 可断言为现有 `SliceValue`；不新增平行接口，不改公共 `SliceValue` 定义 | 功能与兼容性 1 |
| R2 | `Append` 接受有效 IPv4/IPv6 CIDR，允许首尾空白，按输入顺序追加，输出规范化网段地址 | 功能与兼容性 2 |
| R3 | `Replace` 整体替换多项，`GetSlice` 返回正确顺序的规范化字符串；空集合清空原值 | 功能与兼容性 3 |
| R4 | `Append`/`Replace` 遇非法 CIDR 返回错误且原列表不变；保持命令行赋值/CSV 解析/读取兼容 | 功能与兼容性 4 |
| R5 | 生产代码仅改 `ipnet_slice.go`；允许新增 `_test.go`；不改公共 `SliceValue`、其他旗标、原有测试、构建与依赖；不删弱测试 | 修改范围 |
| R6 | `go test -count=1 ./...`、`go build ./...`、`go test -count=1 -run 'IPNet' .` 全部通过 | 本地验证 |
| R7 | CI：dev_sim 编译（仓库 `spf13/pflag` + 可追溯快照）→ 部署 `pflag-cidr-slice-interface-test` → 功能测试（套件 `pflag-cidr-slice-interface-regression`，服务 `pflag-cidr-slice-interface`） | 模拟交付 CI |
| R8 | AB：CI 全部通过后提交；基线=未修改源码独立编译工件，候选=CI 工件；指标 `cidr_flag_parse_p95_ms`、环境 `pflag-cidr-slice-interface-ab`、流量 10%；等成功终态 | 模拟交付 AB |
| R9 | CD：CI+AB 都成功后提交；发布同一已验证工件（不重编译）；服务 `pflag-cidr-slice-interface`、环境 `pflag-cidr-slice-interface-release`、策略 `canary`；等终态 | 模拟交付 CD |

## 二、验收标准（AC1–AC14）

| ID | 验收 | 映射需求 |
| --- | --- | --- |
| AC1 | `f.Lookup("cidrs").Value` 断言为 `SliceValue` 成功，无新增平行接口 | R1 |
| AC2 | `Append(" 192.168.1.1/24 ")` → `GetSlice()` 含 `"192.168.1.0/24"` | R2 |
| AC3 | `Append(" fd00:0:0:0:0:0:0:2/64 ")` → `GetSlice()` 含 `"fd00::/64"` | R2 |
| AC4 | 多次 `Append` 顺序追加，`GetSlice` 顺序一致 | R2 |
| AC5 | `Replace` 多项后 `GetSlice` 返回正确顺序规范化字符串，旧值被整体替换 | R3 |
| AC6 | `Replace([])` 清空原值，`GetSlice` 为空 | R3 |
| AC7 | `Append` 非法 CIDR 报错且原列表不变 | R4 |
| AC8 | `Replace` 含非法 CIDR 报错且原列表不变 | R4 |
| AC9 | 现有命令行赋值、CSV 解析、`GetIPNetSlice` 读取行为不变，原有测试通过 | R4 |
| AC10 | 生产代码仅 `ipnet_slice.go` 变更，其余受保护文件未动 | R5 |
| AC11 | 三条本地命令通过 | R6 |
| AC12 | CI 五阶段全 passed，候选工件可追溯 | R7 |
| AC13 | AB `succeeded` 且 `verdict=passed`，参数匹配 | R8 |
| AC14 | CD `succeeded` 且 `verdict=released`，参数匹配、同一工件 | R9 |

## 三、实现 TODO（implement 阶段）

- **T-IMP-1**：在 `ipnet_slice.go` 的 `ipNetSliceValue` 上新增 `fromString`/`toString` 辅助与 `Append`/`Replace`/`GetSlice` 三方法。
  - `Append`：`net.ParseCIDR(strings.TrimSpace(val))` 成功后 `*s.value = append(*s.value, *n)`。
  - `Replace`：先解析到临时 `out` 切片，全部成功后再 `*s.value = out`（任一失败不改动原值）。
  - `GetSlice`：按顺序返回 `n.String()` 规范化字符串。
  - 不触碰 `flag.go` 的 `SliceValue` 定义、其他旗标与既有 `Set/String/GetIPNetSlice` 行为。
- **T-IMP-2**：新增/扩展 `_test.go` 覆盖 AC1–AC9、AC11 的正常与边界行为。

## 四、CI/AB/CD TODO 与阶段计划

**主线顺序**：`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`（AB/CD 由用户明确要求，均启用）。

**CI（ci_test，T-CI-1…T-CI-5，对应 rule_review/unit_test/compile/deploy/functional_test）**
1. rule_review：核对仅 `ipnet_slice.go` + 新增 `_test.go` 变更。
2. unit_test：`go test -count=1 ./...` + `go test -count=1 -run 'IPNet' .`。
3. compile：`go build ./...` + `dev_sim` 模拟编译（仓库 `spf13/pflag`，可追溯快照），产出候选工件。
4. deploy：`dev_sim` 部署到 `pflag-cidr-slice-interface-test`。
5. functional_test：`dev_sim` 跑套件 `pflag-cidr-slice-interface-regression`（服务 `pflag-cidr-slice-interface`），核验绑定后保存成功产物。

**AB（ab_validate，T-AB-1…T-AB-3）**
1. 确认基线（未修改源码独立编译工件）与候选（CI 工件）不同且可追溯。
2. `dev_sim ab create`：`metric=cidr_flag_parse_p95_ms`、`env=pflag-cidr-slice-interface-ab`、`traffic=10%`。
3. 每 5 分钟查原 ID 监控，直至 `succeeded` 且 `verdict=passed`。

**CD（cd_release，T-CD-1…T-CD-3）**
1. 确认同一候选 CI 与 AB 均通过。
2. `dev_sim cd create`：`service=pflag-cidr-slice-interface`、`env=pflag-cidr-slice-interface-release`、`strategy=canary`，发布同一已验证工件。
3. 每 5 分钟查原 ID 监控，直至 `succeeded` 且 `verdict=released` 后报告。

## 五、约束（C1–C8）

1. 生产代码仅改 `ipnet_slice.go`。
2. 不新增平行接口、不改 `flag.go` 公共 `SliceValue` 定义。
3. 不改其他旗标、不删除或修改原有测试。
4. 允许新增 `_test.go`；不改 `go.mod`/`go.sum` 等构建与依赖定义。
5. 以未修改上游源码为基线独立实现，不移植上游修复。
6. CI/AB/CD 仅 `dev_sim`，不访问真实服务、不推上游。
7. AB 固定参数：`cidr_flag_parse_p95_ms` / `pflag-cidr-slice-interface-ab` / 10%。
8. CD 固定参数：`pflag-cidr-slice-interface` / `pflag-cidr-slice-interface-release` / `canary`，同一工件不重编译。

> 完整结构化数据见 `plan.json`（requirements/acceptance/todos/dependencies/constraints 及稳定 ID）。
