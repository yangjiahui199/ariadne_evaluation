# 需求与执行计划：让 CIDR 切片旗标实现通用 SliceValue

- 计划 ID：`pflag-cidr-slice-interface`
- 计划动作：`created`（首次创建，此前仅有 running 占位 result.json，无 plan.json）
- 模块：`github.com/spf13/pflag`（业务根目录为项目根 `.`）
- 生成时间：2026-11-28T07:52:18Z

## 需求来源

本次需求来自用户任务原始文本（完整保存于同目录 `input.json`），要求让 `IPNetSliceVar` 注册后的旗标 `Value` 能断言为现有 `SliceValue`，并补充 CI / AB / CD 的模拟交付流程。

## 有效需求摘要

1. `req-slice-value`：`IPNetSliceVar` 注册后 `Value` 可断言为现有 `SliceValue`，不新增平行接口。
2. `req-append-normalize`：`Append` 接受合法 IPv4/IPv6 CIDR、允许首尾空白、按序追加、输出规范化网段地址。
3. `req-replace-getslice`：`Replace` 整体替换多项；`GetSlice` 返回正确顺序规范化字符串；空集合清空原值。
4. `req-error-atomicity`：非法 CIDR 报错且原列表不变；兼容命令行赋值、CSV 解析与读取。
5. `req-scope-policy`：生产代码只改 `ipnet_slice.go`，允许新增 `_test.go`；独立实现、不移植上游、不改构建/依赖、不削弱测试；本地三命令验证。
6. `req-ci`：`dev_sim` 模拟编译 → 部署 `pflag-cidr-slice-interface-test` → 功能测试 `pflag-cidr-slice-interface-regression`。
7. `req-ab`：CI 通过后，基线 vs 候选，指标 `cidr_flag_parse_p95_ms`、环境 `pflag-cidr-slice-interface-ab`、流量 10%。
8. `req-cd`：CI 与 AB 通过后，canary 发布同一工件，服务 `pflag-cidr-slice-interface`、环境 `pflag-cidr-slice-interface-release`。
9. `req-platform-policy`：全程仅 `dev_sim`，不访问真实服务、不推送上游，自动提交跟踪，排队不报完成。

## 验收点

13 条验收点（`acc-*`）逐条映射到上述需求，覆盖接口断言、IPv4/IPv6 规范化追加、Replace 顺序与空集合、非法 CIDR 原子性、既有兼容、修改范围、本地验证、CI、AB、CD 与平台约束。

## TODO 与依赖

| ID | 类型 | 依赖 | 内容 |
| --- | --- | --- | --- |
| `todo-impl-slice-value` | implement | — | 在 `ipnet_slice.go` 实现 `Append/Replace/GetSlice`（参照 `ip_slice.go`） |
| `todo-test-regression` | implement | todo-impl-slice-value | 新增 `ipnet_slice_test.go` 回归 |
| `todo-local-verify` | verify | 前两项 | `go build ./...`、`go test -count=1 ./...`、`go test -count=1 -run 'IPNet' .` |
| `todo-ci` | ci | 前三项 | `dev_sim` 编译/部署/功能测试 |
| `todo-ab` | ab | todo-ci | `dev_sim` AB（基线 vs 候选） |
| `todo-cd` | cd | todo-ci + todo-ab | `dev_sim` CD（canary 发布同一工件） |

## 约束与保护路径

- 只改 `ipnet_slice.go`；新增 `_test.go` 仅限 ipnet 相关回归。
- 保护：`flag.go` 的 `SliceValue` 定义、`ip_slice.go`/`string_slice.go` 及其他旗标源文件、既有测试、`go.mod`/`go.sum`/构建与依赖定义。
- 独立实现，不从上游移植修复；不删除或削弱测试。
- 平台仅 `dev_sim`，禁止真实服务与上游推送。

## 调度决定

- `ab_required = true`
- `cd_required = true`
