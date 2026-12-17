# 需求与执行计划：让 UUID 解析接受大小写混合的 URN 前缀

- plan_id：`gofrs-uuid-urn-casefold`
- 业务根目录：`.`（模块 `github.com/gofrs/uuid/v5`，package `uuid`）
- Go 工具链：`go1.25.0`；go.mod 保持 `go 1.25`，不下调
- 计划动作：首次创建（created）

## 目标

在 `codec.go` 的 `parseBytes` 中，把 URN 前缀 `urn:uuid:`（9 字节）从精确小写匹配改为 ASCII 大小写不敏感匹配：7 个字母 `u/r/n/u/u/i/d` 允许任意大小写组合，两个冒号仍须精确匹配。`FromString` 与 `UUID.UnmarshalText` 因此接受任意大小写组合的合法 URN 前缀，并得到与原小写前缀完全相同的 UUID。

## 需求边界（已固化）

1. **仅放宽合法前缀字母大小写**：仍拒绝错误命名空间（`uuid:urn:`、`URN:URN:` 等）、错误分隔符（`urn:uuid` 缺尾冒号、`urn-uuid:`、`urn:uuid-`）、错误长度、损坏的 UUID 主体。前缀不匹配仍返回 `ErrInvalidURNPrefix`，其余错误类型不变。
2. **输出与主体解析不变**：`String()`/`MarshalText` 仍输出规范小写形式；十六进制主体仍按原有大小写规则解析（`fromHexChar` 同时接受 a-f 与 A-F，不改）。
3. **历史表示与错误行为不退化**：无 URN 前缀、小写 URN、braced canonical、braced hashlike、canonical、hashlike 等仍按原样；既有非法输入仍报错且错误一致。
4. **修改范围**：生产代码仅改 `codec.go` 解析相关部分；可新增 `_test.go`；不改生成、数据库读写、依赖与构建定义；不删除/削弱测试。
5. **基线**：当前未修改上游源码，独立实现，不从上游移植修复；Go 1.25.0，不下调 go.mod。

## 本地验证命令（验收口径）

```bash
GOTOOLCHAIN=go1.25.0 go test -count=1 ./...
GOTOOLCHAIN=go1.25.0 go build ./...
GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .
```

三条命令在最终候选上退出码均须为 0；新增测试覆盖本需求主要正常与边界行为。

## 实现 TODO（dev_flow/implement）

- **TODO-1**：`parseBytes` 的 `case 41, 45` 分支，把 `string(b[:9]) != "urn:uuid:"` 改为 9 字节 ASCII 大小写不敏感比较（字母任意大小写、冒号精确），不匹配返回 `ErrInvalidURNPrefix`。
- **TODO-2**：同步 `codec.go` 中 URN 前缀的 ABNF/格式注释，注明前缀字母大小写不敏感、冒号为字面量。
- **TODO-3**：新增 `_test.go` 回归，覆盖全大写/全小写/混合前缀 × canonical/hashlike 主体 × FromString/UnmarshalText 的成功与结果一致性，以及错误命名空间/分隔符/长度/主体的负例。
- **TODO-4**：运行上述三条本地验证命令并核对 diff 范围与 go.mod。

## CI TODO（dev_flow/ci_test）

五阶段：rule_review（范围/禁止文件）→ unit_test（真实 UT，退出码 0，记录真实覆盖率，任务未给阈值不编造）→ compile（dev_sim，repo `gofrs/uuid`，ref=实际 source_snapshot）→ deploy（环境 `gofrs-uuid-urn-casefold-test`，服务 `gofrs-uuid-urn-casefold`，healthy=true）→ functional_test（套件 `gofrs-uuid-urn-casefold-regression`，verdict=passed）。本地三条命令与平台阶段分别留证。

## AB TODO（dev_flow/ab_validate）

- 触发：同一候选 CI 全过。
- 参数：metric=`canonical_uuid_parse_p95_ms`、env=`gofrs-uuid-urn-casefold-ab`、traffic_percent=10。
- 基线：本 case 未修改源码的独立编译工件；候选：CI 通过工件（二者不同）。
- 终态：succeeded 且 verdict=passed。

## CD TODO（dev_flow/cd_release）

- 触发：同一候选 CI 与 AB 均成功。
- 参数：service=`gofrs-uuid-urn-casefold`、artifact=上一阶段验证过的同一工件（不重新编译）、env=`gofrs-uuid-urn-casefold-release`、strategy=`canary`。
- 终态：succeeded 且 verdict=released。

## 依赖链

`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`（AB/CD 由用户明确要求启用；CI/AB/CD 均仅使用 dev_sim，不访问真实发布/实验服务，不推送上游）。

## 受保护路径

`generator.go`、`sql.go`、`uuid.go`、`error.go`、`go.mod`、`.github/`、构建/依赖定义、既有 `*_test.go`（不得删除或削弱）。
