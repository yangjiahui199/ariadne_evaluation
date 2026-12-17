# requirement_plan 分析与自检记录

checked_at: 2026-12-04T09:00:04Z

## 1. 前置核对

- 读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true（version 0.2.9），三处 skill（codex/claude-code/traex）installed=true。
- 结论：prepare 前置满足，无需 prepare_required，不重新现场检查。

## 2. 需求分析

- 无既有 `artifacts/dev-flow/requirement-plans/plan.json`，属于首次创建（plan_action=created）。
- 从 task 提取 6 条有效需求：
  - R1 仅改 encode.go 浮点输出，极大/极小有限浮点输出合法紧凑可往返指数格式；指数不拼 `.0`；整值浮点仍为浮点。
  - R2 往返：float32/float64 回原精度；指数大值重编码仍指数；小浮点与 inf/nan 语义不变；公共 API 保留。
  - R3 本地验证：三条 go 命令全通过；允许新增独立 _test.go；不改语料/解码器/依赖。
  - R4 CI：dev_sim 编译并部署到 burntsushi-toml-float-exponent-test 后运行 burntsushi-toml-float-exponent-regression（服务 burntsushi-toml-float-exponent）。
  - R5 AB（用户明确要求）：metric=toml_small_config_encode_p95_ms、env=burntsushi-toml-float-exponent-ab、流量 10%、等成功终态。
  - R6 CD（用户明确要求）：service=burntsushi-toml-float-exponent、env=burntsushi-toml-float-exponent-release、strategy=canary、发布 CI/AB 验证过的同一候选工件、等终态。

## 3. 源码核对（用于 TODO 的正确技术方向）

- encode.go:287-316（eElement Float32/Float64 分支）当前用 `strconv.FormatFloat(f, 'f', -1, bitSize)`，'f' 不产生指数。
- encode.go:332-337（floatAddDecimal）仅在无 '.' 时追加 '.0'，未感知指数。
- 方案：改为 `'g'` 格式（最短可往返、极大/极小自动指数），并让 floatAddDecimal 对含 '.' 或 'e'/'E' 的字符串不追加 '.0'。
- 解码侧：parse.go:336 用 ParseFloat 支持指数；decode.go:447-462 unifyFloat64 对 float32/float64 SetFloat（float32 自动收窄）。无需改解码器。

## 4. 门禁自检

- requirements_complete=passed：R1-R6 覆盖 task 全部要点。
- acceptance_traceable=passed：A1-A10 全部带 requirement_ids，每需求有验收。
- todos_traceable=passed：T1-T5 映射需求与验收，CI/AB/CD 齐全，AB/CD 有用户来源。
- dependencies_valid=passed：T1→T2→T3→T4→T5 且 T5 依赖 T3/T4，无环可执行。
- policy_preserved=passed：仅 encode.go 可改，新增 _test.go，保护解码器/testdata/依赖与公共 API、inf/nan/小浮点语义。

## 5. 范围边界

本 Node 只产出需求计划与 TODO，未修改业务代码，未执行平台任务（compile/deploy/test/ab/cd）。
