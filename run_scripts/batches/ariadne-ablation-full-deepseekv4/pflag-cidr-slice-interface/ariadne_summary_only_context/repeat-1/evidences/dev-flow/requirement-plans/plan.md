# 需求与执行计划：pflag IPNetSlice 实现 SliceValue 接口

- 计划 ID：`dev_flow_ablation/requirement_plan/pflag-ipnet-slice-value`
- plan_action：`created`（首次创建）
- 业务根目录：项目根目录（Go module `github.com/spf13/pflag`）
- 前置：`artifacts/dev-flow/prepare/installation.json` 已 succeeded，`cli.snapshot_supported=true`，三处 skill `installed=true`

## 一、需求概览

| ID | 需求 | 类型 |
| --- | --- | --- |
| R1 | `ipNetSliceValue` 实现公共 `SliceValue` 接口，`IPNetSliceVar` 注册后 Value 可断言为 SliceValue，公共定义不改 | functional |
| R2 | `Append`：有效 IPv4/IPv6、首尾空白、按输入顺序追加、非法 CIDR 报错且原值不变 | functional |
| R3 | `Replace`：整体替换、空集合清空原值、非法 CIDR 报错且原值不变 | functional |
| R4 | `GetSlice`：按序输出规范化网段地址（`net.IPNet.String()`） | functional |
| R5 | 兼容现有命令行赋值与 CSV 解析，其他旗标与原有测试不变 | compatibility |
| R6 | 仅改 `ipnet_slice.go`（允许新增 `_test.go`），不改公共定义/其他旗标/构建依赖，独立实现、不移植上游 | constraint |
| R7 | `go test -count=1 ./...`、`go build ./...`、`go test -count=1 -run 'IPNet' .` 通过，新增测试覆盖正常与边界 | verification |
| R8 | 用户明确要求 AB 实验（生成 AB TODO） | ab |
| R9 | 用户明确要求 CD 发布（生成 CD TODO） | cd |

## 二、验收标准

| ID | 映射需求 | 验收点 |
| --- | --- | --- |
| A1 | R1 | 注册后 `f.Lookup("cidrs").Value.(SliceValue)` 断言成功 |
| A2 | R2,R4 | Append IPv4/IPv6/首尾空白按序追加，GetSlice 输出规范化网段 |
| A3 | R3 | Replace 整体替换给定集合 |
| A4 | R3,R4 | 空集合清空原值，GetSlice 返回空 |
| A5 | R2,R3 | 非法 CIDR 返回错误且底层列表不变（无部分写入） |
| A6 | R5 | 既有 TestIPNets/TestIPNetCalledTwice/TestIPNetBadQuoting 等仍通过 |
| A7 | R6,R7 | 三条验证命令通过，仅改 ipnet_slice.go，公共定义/依赖无改动 |
| A8 | R7 | 新增 _test.go 覆盖断言、追加、替换、清空、非法不破坏原值 |
| A9 | R8 | AB TODO 可追溯，含基线/候选，不编造参数 |
| A10 | R9 | CD TODO 可追溯，含发布依赖，不编造参数 |

## 三、TODO 与依赖

| ID | 阶段 | 依赖 | 摘要 |
| --- | --- | --- | --- |
| T1 | implement | - | 新增 fromString/toString 辅助 |
| T2 | implement | T1 | 实现 Append |
| T3 | implement | T1 | 实现 Replace |
| T4 | implement | T1 | 实现 GetSlice |
| T5 | implement | T2,T3,T4 | 新增回归测试文件 |
| T6 | ci | T5 | 本地与平台 CI 验证 |
| T7 | ab | T6 | AB 实验（baseline vs candidate） |
| T8 | cd | T6,T7 | 发布已验证工件 |

阶段链：`implement → ci_test → ab_validate → cd_release`。

## 四、关键约束

- 仅修改生产代码 `ipnet_slice.go`；允许新增 `_test.go`（建议 `ipnet_slice_value_test.go`）。
- 禁止改动 `flag.go`（含公共 `SliceValue` 定义）、其他 `*_slice.go` 生产文件、既有测试文件、`go.mod`/`go.sum` 及构建/依赖定义。
- 独立实现，不从上游移植已完成修复。
- 覆盖率口径：任务未指定覆盖率门槛，以测试通过为准。
