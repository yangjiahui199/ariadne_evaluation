# rule_review 报告（attempts/0001）

## 结论
passed —— 候选差异真实检查无违规。

## 变更范围核对

| 文件 | 变更 | 允许范围 | 结论 |
| --- | --- | --- | --- |
| gjson.go | +139 行（Result.All/Keys/Values + iter import） | 生产实现仅限 gjson.go（C-1） | 通过 |
| go.mod | go 1.12 -> 1.23，require 未变 | 仅允许 go 指令调到 1.23（C-3） | 通过 |
| README.md | +32 行接口文档 | 接口文档仅限 README.md（C-3） | 通过 |
| iter_test.go | 新增回归测试 | 测试仅限 gjson_test.go 或新增 _test.go（C-2） | 通过 |

## 禁止文件核对

| 禁止项 | 状态 |
| --- | --- |
| go.sum | 未修改（git diff 为空） |
| 依赖 require 块 | 未修改（保留 tidwall/match v1.1.1、tidwall/pretty v1.2.0） |
| 现有测试 gjson_test.go | 未修改 |
| .github/ 与其他构建规则 | 未修改 |
| ci-fixtures/ 及 go-cache | 未修改（git status 无 M；sha256 保持不变） |

## 快照

- baseline_snapshot: 102f1232bb0c8b261bf8d801bd3644e316f4002a3de1852a7181ac7093f811b8
- review_snapshot: 47b0113344ac116d6bf27878d252713409bcda339cb0cea6e9c3c53c872c2179
- review_snapshot_generated_at: 2026-12-05T07:23:30Z
- source_snapshot: efce6dc8a0216bdbeb11dcc785fef696ad8ab9843eb29d5dda066f88064733af

## 独立实现核对

- 实现为本仓库基于当前源码独立编写（新增方法仅依赖现有 parseString/parseAny/unescape 与 Result 字段，未从上游下载/移植修复）。
- 未删除或削弱任何既有测试（gjson_test.go 未改动）。
- 本地工具链 go1.24.4 linux/amd64（满足 Go 1.23+，AC-6.2）。
- 未修改 GOPROXY 系统配置。

## 违规项
无。
