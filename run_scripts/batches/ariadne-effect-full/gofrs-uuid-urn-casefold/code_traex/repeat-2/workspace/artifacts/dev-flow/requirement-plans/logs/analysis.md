# requirement_plan 分析与自检记录

- 时间（UTC）：2026-11-27T15:50:37Z
- 结论：首次创建计划（plan_action=created），五项门禁全部通过。

## 1. 现状核对

- prepare 前置：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，`cli.installed=true`、`cli.snapshot_supported=true`，三处 skill installed=true；前置满足，无需 prepare_required。
- requirement-plans 目录仅存在 `result.json`（内容为 running），无 plan.json / gate.json / changes.jsonl → 属于首次创建，不复用、不修改。
- 基线构建/测试：`GOTOOLCHAIN=go1.25.0 go test -count=1 ./...`、`go build ./...`、聚焦测试均通过（baseline_status=all passed）。
- Go 版本：go1.25.0 linux/amd64，go.mod `go 1.25`，模块 `github.com/gofrs/uuid/v5`。

## 2. 根因定位

`codec.go` 的 `parseBytes` 对长度 41/45 输入使用大小写敏感的 `string(b[:9]) != "urn:uuid:"` 校验前缀，导致 `URN:UUID:`、`Urn:Uuid:` 等合法混合大小写 URN 被误拒（返回 ErrInvalidURNPrefix）。十六进制主体解析 `fromHexChar` 已大小写不敏感，`String()` 输出规范小写，因此只需放宽前缀的大小写匹配，即可满足需求且不影响输出与主体规则。

## 3. 需求与验收映射

- REQ-URN-CASE-1（接受大小写混合合法 URN 前缀）→ AC-URN-CASE-1。
- REQ-URN-CASE-2（String() 规范输出不变）→ AC-URN-CASE-2。
- REQ-URN-CASE-3（只放宽合法前缀大小写）→ AC-URN-CASE-3、AC-URN-CASE-5。
- REQ-URN-CASE-4（不退化）→ AC-URN-CASE-4。

## 4. AB/CD 判定

任务“模拟交付”章节明确要求：
- AB：同一候选 CI 通过后提交实验（基线=未修改源码独立编译工件，候选=CI 通过工件，指标 canonical_uuid_parse_p95_ms，环境 gofrs-uuid-urn-casefold-ab，流量 10%）。
- CD：CI 和 AB 均成功后发布同一工件（服务 gofrs-uuid-urn-casefold，环境 gofrs-uuid-urn-casefold-release，策略 canary）。

因此 ab_required=true、cd_required=true，均有用户来源，非由能力清单推断。

## 5. 自检

- requirements_complete：passed
- acceptance_traceable：passed
- todos_traceable：passed
- dependencies_valid：passed
- policy_preserved：passed

全部通过后落盘 plan.json、plan.md、gate.json、source-files.json、changes.jsonl，最后原子发布 result.json。
