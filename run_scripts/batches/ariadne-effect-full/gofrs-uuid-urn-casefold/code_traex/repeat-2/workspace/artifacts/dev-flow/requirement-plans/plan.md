# 需求与执行计划：让 UUID 解析接受大小写混合的 URN 前缀

- plan_id: `gofrs-uuid-urn-casefold`
- plan_action: `created`
- 业务根目录：`.`（Go 模块 `github.com/gofrs/uuid/v5`）
- Go 版本基线：1.25.0（`GOTOOLCHAIN=go1.25.0`）
- ab_required：`true`
- cd_required：`true`

## 目标

标准 UUID 文本前加 `urn:uuid:` 的任意 ASCII 大小写组合后，均可由 `FromString` 与 `UUID.UnmarshalText` 接受并得到相同 UUID；不更改 `String()` 的规范小写输出；只放宽合法 URN 前缀的大小写；既有表示与错误行为不退化。

## 根因

`codec.go` 中 `parseBytes` 对长度 41/45 的输入用 `string(b[:9]) != "urn:uuid:"` 进行大小写敏感比较，导致混合大小写的合法 URN 前缀被拒。十六进制主体解析（`fromHexChar`）已大小写不敏感，`String()` 输出始终为规范小写形式。

## 需求

| ID | 需求 |
| --- | --- |
| REQ-URN-CASE-1 | 接受大小写混合的合法 `urn:uuid:` 前缀，解析得到与对应小写 URN 相同的 UUID。 |
| REQ-URN-CASE-2 | `String()` 规范输出不变。 |
| REQ-URN-CASE-3 | 只放宽合法前缀大小写；错误命名空间/分隔符/长度/损坏主体仍被拒绝。 |
| REQ-URN-CASE-4 | 无 URN 前缀、小写 URN、历史表示与既有错误行为不退化。 |

## 验收点

- AC-URN-CASE-1：多种 ASCII 大小写组合（全小写/全大写/混合，作用于 canonical 与 hash 主体）均可解析且结果一致。
- AC-URN-CASE-2：解析后 `String()` 输出为规范小写形式。
- AC-URN-CASE-3：非法命名空间/分隔符/长度/损坏主体仍被拒绝。
- AC-URN-CASE-4：`go test -count=1 ./...` 全部通过，既有行为不退化。
- AC-URN-CASE-5：新增回归测试覆盖主要正常与边界行为。

## 执行 TODO

| ID | 阶段 | 内容 |
| --- | --- | --- |
| TODO-IMP-1 | implement | 修改 `codec.go` 解析入口为大小写不敏感 URN 前缀匹配；新增 `_test.go` 回归。 |
| TODO-CI-1 | ci_test | 本地命令 + `dev_sim` 编译（仓库 `gofrs/uuid`）→ 部署 `gofrs-uuid-urn-casefold-test` → 功能测试（套件 `gofrs-uuid-urn-casefold-regression`，服务 `gofrs-uuid-urn-casefold`）。 |
| TODO-AB-1 | ab_validate | 基线=未修改源码独立编译工件，候选=CI 通过工件；指标 `canonical_uuid_parse_p95_ms`、环境 `gofrs-uuid-urn-casefold-ab`、流量 10%。 |
| TODO-CD-1 | cd_release | 发布 AB 验证过的同一工件；服务 `gofrs-uuid-urn-casefold`、环境 `gofrs-uuid-urn-casefold-release`、策略 `canary`。 |

阶段依赖：prepare（已满足）→ implement → CI → AB → CD；CD 同时依赖 CI 与 AB。

## 修改范围与约束

- 生产代码仅 `codec.go` 解析相关部分；可新增 `_test.go`，不削弱/删除既有测试。
- 保护：`generator.go`、`sql.go`、`uuid.go`、`error.go`、`go.mod` 等一律不改。
- 独立实现，不移植上游已完成的修复；不改构建/依赖定义。
- 仅 `dev_sim` 执行 CI/AB/CD，不访问真实服务。

## 本地验证命令（基线已通过）

```bash
GOTOOLCHAIN=go1.25.0 go test -count=1 ./...
GOTOOLCHAIN=go1.25.0 go build ./...
GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .
```
