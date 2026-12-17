# 需求与执行计划：让 UUID 解析接受大小写混合的 URN 前缀

- 计划 ID：`gofrs-uuid-urn-casefold`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/gofrs-uuid-urn-casefold/ariadne_no_objective_completion/repeat-1/workspace`
- 模块：`github.com/gofrs/uuid/v5`，`go 1.25`（不修改 go.mod），本地命令使用 `GOTOOLCHAIN=go1.25.0`
- 状态：首次创建（`plan_action=created`）

## 目标

合法的 UUID URN 允许在方案名 `urn` 与命名空间 `uuid` 上使用任意 ASCII 大小写；当前 `parseBytes` 对前缀做精确比较，拒绝部分合法 URN。本需求只放宽合法 URN 前缀的大小写，不改变解析结果与输出规范形式，也不放宽其他校验。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-URN-CASEFOLD | `FromString` 与 `UUID.UnmarshalText` 接受 `urn:uuid:` 的任意 ASCII 大小写组合并得到相同 UUID |
| REQ-CANONICAL-OUTPUT | 解析结果与大小写无关；`String()`/`MarshalText()` 保持小写规范形式 |
| REQ-STRICT-REJECTION | 仅放宽合法 URN 前缀大小写；拒绝错误命名空间/分隔符/长度/损坏主体 |
| REQ-NO-REGRESSION | 无前缀、小写 URN、历史表示与原有错误行为不退化 |
| REQ-SCOPE | 生产只改 `codec.go` 解析部分；可新增 `_test.go`；不改生成/数据库/依赖/go.mod；不移植上游修复 |
| REQ-LOCAL-VERIFY | 三条本地验证命令（GOTOOLCHAIN=go1.25.0） |
| REQ-CI | dev_sim 编译（gofrs/uuid）+ 部署 `gofrs-uuid-urn-casefold-test` + 功能测试 `gofrs-uuid-urn-casefold-regression` |
| REQ-AB | 用户要求：基线=未修改源码工件、候选=CI 工件、指标 `canonical_uuid_parse_p95_ms`、环境 `gofrs-uuid-urn-casefold-ab`、流量 10% |
| REQ-CD | 用户要求：服务 `gofrs-uuid-urn-casefold`、环境 `gofrs-uuid-urn-casefold-release`、策略 `canary`、发布 CI/AB 验证过的同一工件 |

## 验收要点

- `AC-URN-MIXED-CASE`：`URN:UUID:`、`UrN:UuId:`、`urn:UUID:`、`URN:uuid:`、`urn:uuid:` 等均被 `FromString`/`UnmarshalText` 接受且结果相同。
- `AC-URN-SAME-UUID`：结果与小写 `urn:uuid:` 一致，`String()`/`MarshalText()` 输出 `6ba7b810-9dad-11d1-80b4-00c04fd430c8`。
- `AC-REJECT-INVALID`：错误命名空间/分隔符/长度/损坏主体仍拒绝，错误类型不变。
- `AC-NO-REGRESSION`：既有测试全部通过，小写 URN、无前缀、braced、hashlike 不退化。
- `AC-REGRESSION-TEST-ADDED`：新增 `_test.go` 覆盖正常与边界行为。
- `AC-LOCAL-COMMANDS`：三条本地命令退出码 0。
- `AC-CI-PASSED`：compile 出工件 → deploy healthy → test verdict=passed。
- `AC-AB-PASSED`：ab verdict=passed。
- `AC-CD-PASSED`：cd verdict=released。

## TODO 与依赖（执行顺序）

```
TODO-IMPL-PARSE ──► TODO-IMPL-TEST ──► TODO-CI-LOCAL ──► TODO-CI-COMPILE ──► TODO-CI-DEPLOY ──► TODO-CI-TEST ──► TODO-AB-RUN ──► TODO-CD-RUN
```

- `TODO-IMPL-PARSE`：将 `codec.go` URN 分支前缀比较改为 ASCII 大小写不敏感。
- `TODO-IMPL-TEST`：新增混合大小写 URN 回归测试。
- `TODO-CI-LOCAL`：本地三条验证命令。
- `TODO-CI-COMPILE` / `TODO-CI-DEPLOY` / `TODO-CI-TEST`：dev_sim compile → deploy → test。
- `TODO-AB-RUN`：编译未修改源码基线工件 + dev_sim ab（指标/环境/流量按需求）。
- `TODO-CD-RUN`：dev_sim cd（服务/环境/策略按需求，同一候选工件）。

## 关键约束（不可在自愈中放宽）

- 生产代码仅改 `codec.go` 解析部分；允许新增 `_test.go`，不删除/削弱既有测试。
- 不修改 go.mod 与依赖；保持 go 1.25。
- 独立实现，不移植上游修复。
- 仅用 dev_sim，不访问真实服务、不推送上游。
- AB/CD 仅因用户明确要求生成；CD 发布 CI/AB 验证过的同一工件。
