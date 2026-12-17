# requirement_plan 分析与门禁自检记录

- 时间: 2026-11-27T11:20:48Z
- plan_action: created（无既有需求计划产物，首次创建）
- 前置: artifacts/dev-flow/prepare/installation.json 已成功（cli.snapshot_supported=true，三处 skill installed=true），故不返回 prepare_required。

## 需求分析

本轮 task 要求修复 BurntSushi/toml 编码器对很大/很小有限浮点数的指数表示与往返转换。已读取源码确认根因：

- `encode.go` 的 `eElement` 中 `reflect.Float32`/`reflect.Float64` 分支（约 287-316 行）对非 NaN/Inf 值一律调用 `strconv.FormatFloat(f, 'f', -1, bitSize)` 强制定点小数，因此 `1e+300` 之类大值被展开为超长定点串、小值被展开为超长小数，且读入时的指数形式无法在重编码中保留。
- `floatAddDecimal`（约 330-337 行）仅在结果不含 `'.'` 时补 `'.0'`。若直接改用 `'g'`/`'e'` 格式，指数串（如 `1e+300`）会被错误拼接成 `1e+300.0`，需要同步调整：仅当结果既无 `'.'` 也无 `'e'`/`'E'` 时才补 `.0`。
- `lex.go` 的词法（`lexFloat`，约 1132-1148 行）已接受 `'.'`/`'-'`/`'+'`/`'e'`/`'E'`，即解码器已能读入 `1e+300`、`-1.5e-300` 等指数形式，本需求只改编码侧、不改解码器。

task 的功能与兼容性、修改范围、本地验证、CI/AB/CD 参数与自动化约束内容自洽，无追加或调整项，故按首次创建（created）固化主计划，未做需求变更。因用户明确要求 AB 与 CD，据此生成 TODO-AB-1 与 TODO-CD-1 并纳入参数；不存在“从 CI/AB 成功推断 AB/CD”的情形。既有测试（TestEncodeRoundTrip 用 Pi=3.145、TestEncodeNaN 用 nan/inf、TestEncode 与 omitzero 覆盖 1.5/2.5/20.0 等）均为普通量级或特殊值，切换为 `'g'`/`'e'` 最短往返格式后应保持既有预期，故不要求修改既有测试，只新增独立 `_test.go`。

## 五项门禁自检

1. requirements_complete = passed
   - REQ-1..REQ-11 全量收录，优先级均为 must，均含 acceptance_criteria 与 evidence_required。
   - 本轮 task 的功能/兼容性要点（指数格式、不拼接 .0、整值浮点仍为浮点、float32/float64 往返精度、指数大值重编码、保留小浮点与 inf/nan 语义）、范围边界、本地验证、CI/AB/CD 参数与自动化约束均已映射进对应 REQ，无遗漏。

2. acceptance_traceable = passed
   - AC-1..AC-11 每条含 requirement_ids；REQ-1..REQ-11 每条含 acceptance_criteria。双向可追溯，无孤儿验收点。

3. todos_traceable = passed
   - 每个 TODO 标注 requirement_ids 与 acceptance_ids。
   - 需求覆盖核对：REQ-1/2/3/4(IMPL-1/2)、REQ-5(IMPL-2)、REQ-6(IMPL-1/2)、REQ-7(LOCAL-1)、REQ-8(CI-1)、REQ-9(AB-1)、REQ-10(CD-1)、REQ-11(CI-1/AB-1/CD-1)，无遗漏。

4. dependencies_valid = passed
   - TODO 依赖：IMPL-1 无依赖；IMPL-2 依赖 IMPL-1；LOCAL-1 依赖 IMPL-1/2；CI-1 依赖 IMPL-1/2 与 LOCAL-1；AB-1 依赖 CI-1；CD-1 依赖 CI-1 与 AB-1。无环，符合 prepare→plan→implement→ci→ab→cd 主线。
   - CI/AB/CD 参数（repo/env/service/suite/metric/traffic/strategy）均落入对应 TODO.params。

5. policy_preserved = passed
   - constraints 完整保留任务给出的 11 条约束；protected_paths 与 allowed_paths 按任务范围固化，未擅自放宽或收窄。

## 结论

五项门禁全部通过，产出 plan.json / plan.md / input.json / source-files.json / gate.json，随后原子发布 result.json（conclusion=succeeded，plan_action=created，invalidated_nodes 为空）。
