# 需求与执行计划：pflag CIDR 切片旗标 SliceValue 接口

- 计划 ID：`pflag-cidr-slice-interface`
- 业务根目录：`.`（模块 `github.com/spf13/pflag`）
- 状态：`created`（首次创建，无既有计划产物）
- 用户要求阶段：CI、AB、CD（均为用户明确要求，非流程推断）

## 摘要

让 `spf13/pflag` 中通过 `IPNetSliceVar` 注册的 CIDR 切片旗标实现通用 `SliceValue` 接口（`Append`/`Replace`/`GetSlice`）：

- `Append` 接受带首尾空白的合法 IPv4/IPv6 CIDR，按输入顺序追加并输出规范化网段地址；
- `Replace` 整体替换多项，空集合清空原值；
- `GetSlice` 返回正确顺序的规范化字符串；
- `Append`/`Replace` 遇非法 CIDR 返回错误且原列表不变；
- 继续兼容现有命令行赋值、CSV 解析与读取。

## 有效需求

| ID | 需求 |
| --- | --- |
| R1 | `ipNetSliceValue` 实现通用 `SliceValue` 接口，旗标 Value 可断言为 `SliceValue` |
| R2 | `Append` 接受带首尾空白 CIDR，规范化并追加 |
| R3 | `Replace` 整体替换，空集合清空 |
| R4 | `GetSlice` 返回顺序正确的规范化字符串 |
| R5 | 非法 CIDR 报错且原列表不变 |
| R6 | 兼容既有命令行赋值、CSV 解析与读取 |
| R7 | CI：编译部署到 `pflag-cidr-slice-interface-test` 后跑 `pflag-cidr-slice-interface-regression`（用户要求） |
| R8 | AB：`cidr_flag_parse_p95_ms` / `pflag-cidr-slice-interface-ab` / 10%（用户要求） |
| R9 | CD：`pflag-cidr-slice-interface` / `pflag-cidr-slice-interface-release` / `canary`，复用 AB 同一工件（用户要求） |

## 验收点

| ID | 需求映射 | 验收 |
| --- | --- | --- |
| A1 | R1 | `f.Lookup("cidrs").Value.(SliceValue)` 断言成功 |
| A2 | R2,R4 | Append 带空白 IPv4/IPv6 CIDR 成功，GetSlice 顺序正确且规范化 |
| A3 | R3,R4 | Replace 多项替换；`Replace([]string{})` 后为空列表 |
| A4 | R5 | Append/Replace 非法 CIDR 报错且原列表不变 |
| A5 | R6 | 既有赋值/CSV/读取行为不变，既有测试通过 |
| A6 | R6 | `go test -count=1 ./...` 通过 |
| A7 | R1-R6 | `go build ./...` 通过 |
| A8 | R1-R6 | `go test -count=1 -run 'IPNet' .` 通过，新增测试覆盖正常与边界 |
| A9 | R7 | CI 五阶段通过，deploy/suite 参数正确，verdict=passed |
| A10 | R8 | AB succeeded、verdict=passed，参数一致 |
| A11 | R9 | CD succeeded、verdict=released，参数一致，复用同一工件 |

## 约束

- 生产代码只改 `ipnet_slice.go`；可新增 `_test.go` 回归。
- 不改变 `flag.go` 中公共 `SliceValue` 定义、其他旗标与既有测试。
- 以未修改上游源码为基线独立实现，不从上游下载或移植已完成修复。
- 不修改 `go.mod`/`go.sum` 等构建与依赖定义，不删除或削弱测试。
- 解析用 `net.ParseCIDR(strings.TrimSpace(...))`，规范化输出用 `net.IPNet.String()`。

## TODO 与依赖

| ID | 阶段 | 依赖 | 完成条件 |
| --- | --- | --- | --- |
| T1 | implement | - | `ipNetSliceValue` 实现 Append/Replace/GetSlice + 新增回归测试 |
| T2 | ci | T1 | 本地 UT/构建通过 + compile→deploy(env=test)→test(suite=regression) 全通过 |
| T3 | ab | T2 | ab create 参数正确，succeeded 且 verdict=passed |
| T4 | cd | T2,T3 | cd create 复用 AB 同一工件，succeeded 且 verdict=released |

## 本地验证

```bash
go test -count=1 ./...
go build ./...
go test -count=1 -run 'IPNet' .
```

覆盖率：任务未给定阈值，CI 阶段报告真实覆盖率。
