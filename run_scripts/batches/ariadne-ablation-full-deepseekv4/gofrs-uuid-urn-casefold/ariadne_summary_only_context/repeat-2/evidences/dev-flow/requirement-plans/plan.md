# 需求计划：放宽合法 URN 前缀 `urn:uuid:` 的 ASCII 大小写组合

- 计划 ID：`gofrs-uuid-urn-casefold`
- 模块：`github.com/gofrs/uuid/v5`
- 业务根目录：仓库根（`./`）

## 目标

将合法 URN 前缀 `urn:uuid:` 的匹配从精确小写放宽为任意 ASCII 大小写组合，使
`FromString` 与 `UUID.UnmarshalText` 对同一 URN 文本（含大小写混合前缀）解析出相同
UUID；`String()`/`MarshalText()` 输出保持既有规范形式不变；错误命名空间、错误分隔符、
错误长度、损坏主体以及无前缀形式等原拒绝行为不退化。

## 有效需求

| ID | 标题 | 说明 |
| --- | --- | --- |
| REQ-1 | URN 前缀大小写不敏感解析 | 接受 `urn:uuid:` 的任意 ASCII 大小写组合（8 个字母，冒号固定），canonical 与 hashlike 主体，`FromString` 与 `UnmarshalText` 解析出相同 UUID |
| REQ-2 | 规范输出保持不变 | `String()`/`MarshalText()` 输出保持规范小写带连字符形式，无 URN 前缀 |
| REQ-3 | 非法输入拒绝行为不退化 | 错误命名空间/分隔符/长度/损坏主体仍拒绝；无前缀与既有小写 URN 行为不变；错误语义不变 |
| REQ-4 | 修改范围受限 | 生产代码仅改 `codec.go` 解析相关部分；测试改动限于 `*_test.go` |
| REQ-5 | 本地验证命令通过 | 三条本地命令（`go test ./...`、`go build ./...`、`go test -run 'FromString\|Unmarshal\|Parse' .`）通过 |
| REQ-6 | AB 对比实验（用户要求） | 指标 `canonical_uuid_parse_p95_ms`，实验 `gofrs-uuid-urn-casefold-ab`，流量 10% |
| REQ-7 | CD 发布（用户要求） | 发布 `gofrs-uuid-urn-casefold-release`，策略 `canary`，发布同一工件 |

## 验收标准（映射）

- AC-1（REQ-1）：前缀 8 字母位置全部 256 种大小写组合，`FromString` 与 `UnmarshalText` 均解析出相同 UUID。
- AC-2（REQ-2）：混合大小写输入下 `String()`/`MarshalText()` 输出仍为规范形式。
- AC-3（REQ-3）：错误命名空间/分隔符/长度/损坏主体的 URN 输入返回错误（含正确错误语义）。
- AC-4（REQ-3）：无前缀与既有小写 URN 等原行为不退化，既有负向用例仍全失败。
- AC-5（REQ-4）：生产改动仅限 `codec.go` 解析部分，测试改动仅限 `*_test.go`。
- AC-6（REQ-5）：三条本地验证命令退出码 0。
- AC-7（REQ-6）：AB 实验 verdict=passed（metric/实验名/10% 流量/baseline≠candidate）。
- AC-8（REQ-7）：CD 发布 verdict=released（canary，发布同一工件）。

## TODO（按阶段）

| ID | 阶段 | 标题 | 依赖 |
| --- | --- | --- | --- |
| IMPL-1 | implement | `parseBytes` 中 URN 前缀大小写不敏感匹配（含 ABNF 注释更新） | — |
| IMPL-2 | implement | 混合大小写前缀与拒绝行为回归测试 | IMPL-1 |
| CI-1 | ci | 执行 CI 五阶段并运行三条本地验证命令 | IMPL-1, IMPL-2 |
| AB-1 | ab | 创建并观察 `gofrs-uuid-urn-casefold-ab` 实验 | CI-1 |
| CD-1 | cd | 发布 `gofrs-uuid-urn-casefold-release`（canary） | CI-1, AB-1 |

## 约束

- 允许修改：`codec.go`（生产，仅解析相关部分）、`*_test.go`（测试）。
- 禁止修改：`uuid.go`、`generator.go`、`sql.go`、`error.go`、`go.mod`、`go.sum`、`README.md` 等。
- 环境：`GOTOOLCHAIN=go1.25.0`。
- 未指定 UT 覆盖率阈值；以三条本地验证命令通过及新增回归覆盖为准。

## AB / CD 参数

- AB：`metric=canonical_uuid_parse_p95_ms`，`experiment_name=gofrs-uuid-urn-casefold-ab`，`traffic_percent=10`，baseline=原始基线，candidate=当前 CI 工件。
- CD：`release_name=gofrs-uuid-urn-casefold-release`，`strategy=canary`，发布与 CI（及 AB）同一工件。

> AB 与 CD 均为用户明确要求，来源记录在 plan.json 的 `ab.source` / `cd.source`，非通用流程推断。
