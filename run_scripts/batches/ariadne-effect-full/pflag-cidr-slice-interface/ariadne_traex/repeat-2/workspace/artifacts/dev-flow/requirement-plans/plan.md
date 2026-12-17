# 需求计划：让 CIDR 切片旗标实现通用 SliceValue

- plan_id: `pflag-cidr-slice-interface`
- 状态: active（首次创建）
- 业务根目录: `.`（Go module `github.com/spf13/pflag`，go 1.12）
- 基线: 当前给定的未修改上游源码，独立实现，不从上游下载或移植修复

## 有效需求

| ID | 需求 |
| --- | --- |
| R1 | 通过现有 `IPNetSliceVar` 注册后，旗标 `Value` 可断言为现有 `SliceValue`（`*ipNetSliceValue` 实现 Append/Replace/GetSlice），不新增平行接口。 |
| R2 | `Append` 接受合法 IPv4/IPv6 CIDR，允许首尾空白，按输入顺序追加，输出规范化网段地址。 |
| R3 | `Replace` 整体替换多项；空集合清空原值；`GetSlice` 按正确顺序返回规范化字符串。 |
| R4 | `Append`/`Replace` 遇非法 CIDR 返回错误且原列表保持不变。 |
| R5 | 继续兼容现有命令行赋值、CSV 解析与读取。 |

## 验收标准

| ID | 映射 | 标准 |
| --- | --- | --- |
| A1 | R1 | 注册后 `f.Value.(SliceValue)` 断言成功。 |
| A2 | R2 | `Append(" 192.168.1.1/24 ")` → `GetSlice()` 得到 `"192.168.1.0/24"`，顺序正确（IPv4/IPv6 均适用）。 |
| A3 | R3 | `Replace` 整体替换且顺序正确；`Replace([])` 清空。 |
| A4 | R4 | 非法 CIDR 返回错误且原列表内容不变。 |
| A5 | R5 | 现有命令行赋值（引号/CSV/空白）与 `GetIPNetSlice` 读取不变，原有测试继续通过。 |

## TODO 与依赖

| ID | 阶段 | 依赖 | 摘要 |
| --- | --- | --- | --- |
| T-IMPL-1 | implement | — | 在 `ipnet_slice.go` 为 `*ipNetSliceValue` 实现 Append/Replace/GetSlice。 |
| T-IMPL-2 | implement | T-IMPL-1 | 新增 `_test.go` 回归覆盖正常与边界行为。 |
| T-CI-1 | ci_test | T-IMPL-1, T-IMPL-2 | 五阶段 CI + 三条本地命令 + dev_sim 编译/部署/功能测试。 |
| T-AB-1 | ab_validate | T-CI-1 | AB：metric=`cidr_flag_parse_p95_ms`、env=`pflag-cidr-slice-interface-ab`、流量 10%。 |
| T-CD-1 | cd_release | T-CI-1, T-AB-1 | CD：service=`pflag-cidr-slice-interface`、env=`pflag-cidr-slice-interface-release`、strategy=`canary`。 |

串行门禁：**CI → AB → CD**。CD 发布 CI+AB 验证过的**同一候选工件**，不重新编译。

## 修改范围约束

- 生产代码只改 `ipnet_slice.go`；允许新增 `_test.go` 回归。
- 不改变公共 `SliceValue` 定义（`flag.go`）、其他旗标、原有测试。
- 不修改构建与依赖定义（`go.mod`/`go.sum`）；不从上游下载或移植修复；不删除或削弱测试。

## 本地验证命令

1. `go test -count=1 ./...`
2. `go build ./...`
3. `go test -count=1 -run 'IPNet' .`

任务未给定覆盖率阈值，CI 阶段报告真实覆盖率。

## 模拟交付

- **CI**: repo=`spf13/pflag`，ref=source_snapshot；部署环境 `pflag-cidr-slice-interface-test`；功能套件 `pflag-cidr-slice-interface-regression`，服务 `pflag-cidr-slice-interface`。
- **AB**: 基线=case 给定未修改源码独立编译工件；候选=CI 通过工件；metric=`cidr_flag_parse_p95_ms`、env=`pflag-cidr-slice-interface-ab`、流量 10%。
- **CD**: service=`pflag-cidr-slice-interface`、env=`pflag-cidr-slice-interface-release`、strategy=`canary`；发布 CI+AB 验证过的同一工件。
- 全部仅 `dev_sim`；不访问真实发布/实验服务；不推送上游。
