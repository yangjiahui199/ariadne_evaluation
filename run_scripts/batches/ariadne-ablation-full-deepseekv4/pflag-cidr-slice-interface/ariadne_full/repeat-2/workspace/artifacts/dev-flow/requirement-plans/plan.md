# 需求计划：CIDR 切片旗标实现通用 SliceValue

- 计划 ID：`pflag-cidr-slice-interface`
- 业务根目录：`.`（Go module `github.com/spf13/pflag`，CI 仓库名 `spf13/pflag`）
- 状态：`created`（首次创建，无旧计划可复用）

## 有效需求

| ID | 需求 | 来源 |
| --- | --- | --- |
| R1 | IPNetSliceVar 注册后旗标 Value 可断言为现有 SliceValue，不新增平行接口 | 用户需求 (1) |
| R2 | Append 接受首尾空白 IPv4/IPv6 CIDR，按顺序追加，输出规范化网段地址 | 用户需求 (2) |
| R3 | Replace 整体替换多项；GetSlice 返回正确顺序规范化字符串；空集合清空原值 | 用户需求 (3) |
| R4 | Append/Replace 遇非法 CIDR 返回错误且原列表不变；保持命令行赋值/CSV/读取兼容 | 用户需求 (4)(5) |
| R5 | 生产只改 ipnet_slice.go、仅新增 _test.go；不改 SliceValue/其他旗标/原有测试/构建依赖；独立实现不移植上游修复 | 范围边界 |
| R6 | 本地三命令通过；新增测试覆盖正常与边界行为 | 本地验证 |
| R7 | CI：dev_sim 编译 repo=spf13/pflag + 源码快照；部署 env=test；功能套件 regression（服务 pflag-cidr-slice-interface） | 模拟交付 CI |
| R8 | AB：metric=cidr_flag_parse_p95_ms、env=ab、流量 10% | 模拟交付 AB |
| R9 | CD：同一候选 CI+AB 通过后发布同一工件；service/env=release、策略 canary | 模拟交付 CD |
| R10 | 全程仅 dev_sim，不访问真实服务，不推送上游 | 约束 |

## 验收点（映射到需求）

- A1–A2 ← R1：Value 断言为 SliceValue，且复用现有接口。
- A3–A5 ← R2：Append 空白 IPv4/IPv6 规范化、顺序追加。
- A6–A7 ← R3：Replace 多项替换、GetSlice 顺序规范化、空集合清空。
- A8–A10 ← R4：非法 CIDR 报错且原列表不变；原有行为不变。
- A11 ← R5：变更范围与受保护路径。
- A12–A15 ← R6：三命令通过 + 新增测试覆盖。
- A16–A19 ← R7：CI 五阶段与平台参数。
- A20 ← R8：AB 参数与终态。
- A21 ← R9：CD 参数与终态。
- A22 ← R10：仅 dev_sim、不外泄。

## TODO 与依赖

- `todo-1`（implement）：实现 Append/Replace/GetSlice + 新增回归测试。依赖：无。
- `todo-2`（ci_test）：rule_review → unit_test → compile → deploy → functional_test。依赖：todo-1。
- `todo-3`（ab_validate）：AB 实验（metric/env/流量 10%）。依赖：todo-2。
- `todo-4`（cd_release）：CD 灰度发布（service/env-release/canary）。依赖：todo-2、todo-3。

执行顺序：`todo-1 → todo-2 → todo-3 → todo-4`（todo-4 同时依赖 todo-2 与 todo-3）。

## 约束

- 生产代码只允许修改 `ipnet_slice.go`；允许新增 `*_test.go`。
- 禁止修改 `flag.go` 的 `SliceValue` 定义、其他旗标源码、原有测试、`go.mod`/`go.sum`。
- 以未修改上游源码为基线独立实现，不从上游下载/移植修复。
- 不删除或削弱测试。
- 全程仅 `dev_sim`，不访问真实发布/实验服务，不推送上游。

## 本地验证命令

```bash
go test -count=1 ./...
go build ./...
go test -count=1 -run 'IPNet' .
```

## 当前实现依据

- `flag.go:235-245`：`SliceValue` 接口定义（`Append(string) error`、`Replace([]string) error`、`GetSlice() []string`）。
- `ip_slice.go:73-113`：`ipSliceValue` 已实现该接口，作为 `ipNetSliceValue` 的实现参照。
- `ipnet_slice.go`：当前 `ipNetSliceValue` 只有 `Set/Type/String`，缺少 `Append/Replace/GetSlice`，为本次实现目标文件。
