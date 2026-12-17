# requirement_plan 分析与自检记录

时间：2026-12-03T20:45:14Z
节点：dev_flow_ablation/requirement_plan
plan_action：created（首次创建，无既有 requirement-plans 产物）

## 1. 前置核验

- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded；
  cli.installed=true、cli.snapshot_supported=true、cli.version=0.2.9；
  skills.codex/claude-code/traex.installed 均为 true。
- 结论：前置满足，无需 prepare_required。

## 2. 现有产物核验

- artifacts/dev-flow/ 下仅存在 prepare/，无 requirement-plans/、implementations/、ci-tests/、experiments/、releases/。
- 判定：首次创建计划，plan_action=created，不存在复用或修改场景，无需 changes.jsonl。

## 3. 需求分析（源码依据）

- encode.go:287-316：eElement 对 Float32/Float64 使用 strconv.FormatFloat(f, 'f', -1, 32/64)，
  很大/很小浮点会得到超长十进制展开；再经 floatAddDecimal（encode.go:332-337）在无 '.' 时追加 '.0'。
- encode.go:287-313：inf/nan 分支在 FormatFloat 之前单独处理，输出 inf/-inf/nan/-nan。
- encode_test.go:431-441（TestEncodeNaN）、899-905（float fields 1.5/2.5）：既有小浮点与 inf/nan 期望，构成 R6 的回归基线。
- decode_test.go:342-355：float32/float64 越界与精度用例，说明 Decode 对指数与十进制均支持，往返可验证。
- error_test.go:167-175：float32 越界 out-of-range 文案，说明指数大值需保持合法以免误报越界。

## 4. 目标效果与实现建议（供 implement 参考，非本阶段修改）

- 将 FormatFloat 格式 'f' 改为 'g'（prec=-1，bitSize 保持 32/64）：大/小值输出指数、普通值保持十进制、最短往返表示。
- floatAddDecimal 改为：字符串含 '.' 或含 'e'/'E' 时直接返回，否则追加 '.0'。这样整值浮点仍得到 '2.0'，指数形式不再出现 '1e+300.0'。
- 该方向同时满足 R1-R6；最终以新增回归测试与既有测试为准。

## 5. 五项门禁自检

- requirements_complete：passed（11 条需求覆盖任务全部语义）。
- acceptance_traceable：passed（每条验收可追溯，每条需求有验收覆盖）。
- todos_traceable：passed（5 条 TODO 带需求/验收映射，CI/AB/CD 由用户明确要求驱动）。
- dependencies_valid：passed（T1→T2→T3→T4→T5，T5 依赖 T3+T4，无环）。
- policy_preserved：passed（C1-C6 未放宽，AB 指标/流量与 CD canary 按用户要求保留）。

## 6. 结论

- 五项门禁全部通过，原子发布 succeeded result.json。
- invalidated_nodes=[]（首次创建，无旧实现/CI/AB/CD 证据需要失效）。
