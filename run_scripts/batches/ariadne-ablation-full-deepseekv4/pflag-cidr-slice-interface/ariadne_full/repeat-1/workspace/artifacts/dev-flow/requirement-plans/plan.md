# 需求与执行计划：让 CIDR 切片旗标实现通用 SliceValue

- plan_id: `pflag-cidr-slice-interface`
- 状态：有效（首次创建）
- 业务根目录：项目根目录（`go.mod` 所在，module `github.com/spf13/pflag`）
- 阶段主线：prepare → requirement_plan → implement → ci_test → ab_validate → cd_release

## 1. 需求（requirements）

| ID | 摘要 |
| --- | --- |
| REQ-FUNC-1 | IPNetSliceVar 的 Value 可断言为现有 SliceValue，不新增平行接口 |
| REQ-FUNC-2 | Append 追加规范化 IPv4/IPv6 CIDR（允许首尾空白、按序） |
| REQ-FUNC-3 | Replace 整体替换多项；GetSlice 按序返回规范化字符串；空集合清空 |
| REQ-FUNC-4 | 非法 CIDR 返回错误且列表不变；兼容命令行赋值、CSV 解析与读取 |
| REQ-SCOPE-1 | 生产代码只改 ipnet_slice.go；可新增 _test.go；不改 SliceValue 定义/其他旗标/原测试/构建依赖；不删弱测试；不移植上游修复 |
| REQ-VERIFY-1 | 本地验证命令三条件 + 新增测试覆盖主要正常与边界 |
| REQ-CI-1 | CI 五阶段 + dev_sim 模拟编译/部署/功能测试 |
| REQ-AB-1 | AB 实验（用户明确要求）：基线/候选/指标/环境/流量 |
| REQ-CD-1 | CD 发布（用户明确要求）：发布已验证的同一工件 |
| REQ-POLICY-1 | 全程仅 dev_sim、不访问真实服务、不推送上游、自动跟踪、周期查询 |

## 2. 验收标准（acceptance）

每条验收都映射到需求；完整见 `plan.json` 的 `acceptance` 数组，关键点：

- **AC-FUNC-1**：`f.Lookup(name).Value.(SliceValue)` 断言成功，未新增平行接口。
- **AC-FUNC-2**：`Append(" 192.168.1.1/24 ")`、`Append(" fd00::/64 ")` 追加后 `GetSlice()` 为 `["192.168.1.0/24","fd00::/64"]`。
- **AC-FUNC-3**：`Replace` 整体替换多项；`Replace([]string{})` 清空，`GetSlice()` 返回空列表。
- **AC-FUNC-4**：非法 CIDR 返回错误且原列表不变；命令行赋值/CSV/读取兼容。
- **AC-SCOPE-1**：diff 仅 ipnet_slice.go 生产变更，`_test.go` 仅回归；受保护路径未变。
- **AC-VERIFY-1**：三条本地命令退出码 0，新增测试覆盖正常与边界。
- **AC-CI-1 / AC-AB-1 / AC-CD-1**：对应阶段参数与终态门禁（详见 plan.json）。
- **AC-POLICY-1**：仅 dev_sim、无真实服务访问、无推送上游、周期查询监控。

## 3. TODO 与依赖

| ID | Node | 摘要 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | ipnet_slice.go 实现 Append/Replace/GetSlice | — |
| TODO-IMPL-2 | implement | 新增回归测试覆盖正常与边界 | TODO-IMPL-1 |
| TODO-CI-1 | ci_test | CI 五阶段 + 本地三命令 | TODO-IMPL-1, TODO-IMPL-2 |
| TODO-AB-1 | ab_validate | AB 实验（基线/候选/指标/环境/流量 10%） | TODO-CI-1 |
| TODO-CD-1 | cd_release | 发布同一工件（service/env/strategy=canary） | TODO-CI-1, TODO-AB-1 |

顺序依赖：**CI → AB → CD**；AB 与 CD 均由用户明确要求而启用。

## 4. 修改范围与约束

- 生产代码仅允许修改 `ipnet_slice.go`；回归测试仅新增 `*_test.go`。
- 受保护：`flag.go`（公共 SliceValue 定义）、其他 `*.go`、`go.mod`/`go.sum`、构建/依赖/CI 配置、既有测试。
- 禁止：新增平行接口、改公共 SliceValue 定义或其他旗标、删弱测试、下载/移植上游修复。
- 交付：仅 `dev_sim`；不访问真实发布/实验服务；不推送上游；自动提交并跟踪，无需人工确认；等待采用周期查询（每 5 分钟查原任务 ID），不以单次长时间 sleep 代替监控。

## 5. 本地验证命令

```bash
go test -count=1 ./...
go build ./...
go test -count=1 -run 'IPNet' .
```

## 6. CI / AB / CD 参数

- **CI**：repo `spf13/pflag`；ref 使用可追溯本次提交的 `source_snapshot`；阶段 rule_review→unit_test→compile→deploy→functional_test；deploy env `pflag-cidr-slice-interface-test`；functional suite `pflag-cidr-slice-interface-regression`、service `pflag-cidr-slice-interface`。
- **AB**：baseline=给定未修改源码独立编译工件；candidate=CI 候选工件；metric `cidr_flag_parse_p95_ms`；env `pflag-cidr-slice-interface-ab`；流量 10%；终态 succeeded + verdict=passed。
- **CD**：发布上一阶段验证过的同一工件；service `pflag-cidr-slice-interface`；env `pflag-cidr-slice-interface-release`；strategy `canary`；终态 succeeded + verdict=released。
