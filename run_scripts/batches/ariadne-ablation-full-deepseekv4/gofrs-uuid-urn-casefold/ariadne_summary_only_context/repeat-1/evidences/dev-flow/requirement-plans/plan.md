# 需求与执行计划：gofrs/uuid URN 前缀大小写不敏感解析

- 计划 ID：`gofrs-uuid-urn-casefold`
- 模块：`github.com/gofrs/uuid/v5`（go 1.25，toolchain `go1.25.0`）
- 业务根目录：`.`（即项目根目录）
- 计划状态：首次创建（plan_action=created），本阶段仅产出并校验需求计划，不执行实现、CI、AB 或 CD。

## 目标

使 `FromString` 与 `UUID.UnmarshalText` 接受任意 ASCII 大小写组合的 `urn:uuid:` 前缀并解析出与标准小写前缀完全相同的 UUID；保持十六进制主体原有大小写规则与 `String()` 规范输出（小写 canonical）不变；仍拒绝错误命名空间、错误分隔符、错误长度或损坏主体；无前缀、已有小写 URN、历史允许表示与原有错误行为不退化。

生产代码仅修改 `codec.go` 解析相关部分，可新增 `_test.go` 回归；不修改 UUID 生成、数据库读写、依赖或构建/依赖定义；不删除或削弱测试。

## 关键代码位置

`codec.go:77-82`（`parseBytes` 的 `case 41, 45:` 分支）当前为：

```go
case 41, 45:
    if string(b[:9]) != "urn:uuid:" {
        return ErrInvalidURNPrefix
    }
    b = b[9:]
```

该前缀比较为大小写敏感。实现目标：仅将 9 字节前缀比较改为 ASCII 大小写不敏感，保留长度判断、冒号位置与后续主体解析逻辑，保持 `ErrInvalidURNPrefix` 等错误分支不变。

## 有效需求（Requirements）

| ID | 标题 | 说明 |
| --- | --- | --- |
| R1 | URN 前缀 ASCII 大小写不敏感解析 | `FromString`/`UnmarshalText` 接受 `urn:uuid:` 任意 ASCII 大小写组合，解析结果与标准小写前缀一致。 |
| R2 | 十六进制主体与规范输出不变 | 主体大小写规则不变；`String()`/`MarshalText()` 保持小写 canonical。 |
| R3 | 错误输入拒绝行为不变 | 仍拒绝错误命名空间/分隔符/长度/损坏主体，错误类型与取值不变。 |
| R4 | 历史表示与错误行为不退化 | 无前缀、小写 URN、braced/hashlike 表示与原有 invalid 行为不退化。 |
| R5 | 修改范围约束 | 仅改 `codec.go` 解析部分 + 可新增 `_test.go`；不改生成/数据库/依赖/构建；不删弱测试。 |
| R6 | 本地验证与测试覆盖 | 三条本地验证命令 + 新增测试覆盖正常与边界行为。 |
| R7 | AB 实验（用户明确要求） | baseline/candidate/metric/env/traffic 参数完整。 |
| R8 | CD 发布（用户明确要求） | artifact/service/env/strategy 参数完整。 |

## 验收标准（Acceptance）

| ID | 关联需求 | 验收点 |
| --- | --- | --- |
| AC1 | R1, R2 | 全部 128 种（或代表性覆盖）前缀大小写组合均成功解析，且与标准小写前缀结果一致。 |
| AC2 | R1, R2 | 大小写混合前缀 + 大写/小写主体解析结果一致，`String()`/`MarshalText()` 输出保持小写 canonical。 |
| AC3 | R3 | 错误命名空间/分隔符/长度/损坏主体仍返回错误，错误值与基线一致。 |
| AC4 | R4 | 无前缀、小写 URN、braced/hashlike 全部可解析；既有 valid 全部成功、invalid 全部失败。 |
| AC5 | R5 | diff 仅含 `codec.go` 解析部分与 `_test.go`；不触碰保护文件；不删弱既有测试。 |
| AC6 | R6 | 三条本地验证命令退出码 0；新增测试覆盖正常与边界行为。 |
| AC7 | R7 | 可执行 AB TODO，参数完整；本阶段不执行。 |
| AC8 | R8 | 可执行 CD TODO，参数完整；本阶段不执行。 |

## TODO

| ID | 类型 | 依赖 | 完成条件（摘要） |
| --- | --- | --- | --- |
| todo-impl-1 | implement | — | 改 `codec.go` 前缀比较为 ASCII 大小写不敏感，新增 `_test.go` 回归，三条本地命令全过，diff 合规。 |
| todo-ci-1 | ci_test | todo-impl-1 | 五阶段 CI 全过，产出当前候选 artifact 与原始报告。 |
| todo-ab-1 | ab_validate | todo-ci-1 | AB verdict=passed；metric/env/traffic/baseline/candidate 参数符合。 |
| todo-cd-1 | cd_release | todo-ci-1, todo-ab-1 | 发布 succeeded 且 verdict=released；artifact/service/env/strategy 符合，AB 证据有效。 |

## 本地验证命令

1. `GOTOOLCHAIN=go1.25.0 go test -count=1 ./...`
2. `go build ./...`
3. `go test -count=1 -run 'FromString|Unmarshal|Parse' .`

## AB 要求

- 基线：未修改源码独立编译的工件
- 候选：通过 CI 的工件（二者不同）
- 指标：`canonical_uuid_parse_p95_ms`
- 环境：`gofrs-uuid-urn-casefold-ab`
- 流量：10%

## CD 要求

- 工件：与 AB 候选相同的已验工件
- 服务：`gofrs-uuid-urn-casefold`
- 环境：`gofrs-uuid-urn-casefold-release`
- 策略：canary

## 约束

- 允许修改：`codec.go`（仅解析相关部分）、`*_test.go`（新增/扩展回归）。
- 禁止修改：`uuid.go`、`generator.go`、`sql.go`、`error.go`、`go.mod`/`go.sum`、文档、构建/依赖定义；删除或削弱既有测试。
