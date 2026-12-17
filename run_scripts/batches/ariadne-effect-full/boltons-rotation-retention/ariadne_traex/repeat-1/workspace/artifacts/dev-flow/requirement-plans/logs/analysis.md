# requirement_plan 分析与门禁自检记录

- 时间: 2026-11-26T16:53:03Z
- plan_action: created（无既有需求计划产物，首次创建）
- 前置: artifacts/dev-flow/prepare/installation.json 已成功（cli.snapshot_supported=true，三处 skill installed=true），故不返回 prepare_required。

## 需求分析

本轮 task 要求修复 `boltons/fileutils.py` 中 `rotate_file(..., keep=N)` 的备份保留代数缺陷。已读取源码确认缺陷根因：`rotate_file` 在顺延重命名循环（`filename→.1→.2→…→.N`）结束后无条件执行 `if os.path.exists(kept_names[-1]): os.remove(kept_names[-1])`，把刚顺延到 `.N` 的最老一代误删，导致 `keep=N` 只剩 `N-1` 代、`keep=1` 无备份。`keep<1` 先抛 `ValueError` 且不触碰文件、`os.path.splitext` 把编号插入扩展名前，这两处本身正确无需改动。

task 的功能与兼容性、修改范围、本地验证、CI/AB/CD 参数与自动化约束内容自洽，无追加或调整项，故按首次创建（created）固化主计划，未做需求变更。因用户明确要求 AB 与 CD，据此生成 TODO-AB-1 与 TODO-CD-1 并纳入参数；不存在“从 CI/AB 成功推断 AB/CD”的情形。

## 五项门禁自检

1. requirements_complete = passed
   - REQ-1..REQ-11 全量收录，优先级均为 must，均含 acceptance_criteria 与 evidence_required。
   - 本轮 task 的功能/兼容性要点（保留代数、keep=1、keep=0、扩展名/无扩展名、稀疏备份、测试临时目录）、范围边界、本地验证、CI/AB/CD 参数与自动化约束均已映射进对应 REQ，无遗漏。

2. acceptance_traceable = passed
   - AC-1..AC-11 每条含 requirement_ids；REQ-1..REQ-11 每条含 acceptance_criteria。双向可追溯，无孤儿验收点。

3. todos_traceable = passed
   - 每个 TODO 标注 requirement_ids 与 acceptance_ids。
   - 需求覆盖核对：REQ-1(IMPL-1/2)、REQ-2(IMPL-1/2)、REQ-3(IMPL-1/2)、REQ-4(IMPL-1/2)、REQ-5(IMPL-1/2)、REQ-6(IMPL-2/3)、REQ-7(LOCAL-1)、REQ-8(CI-1)、REQ-9(AB-1)、REQ-10(CD-1)、REQ-11(CI-1/AB-1/CD-1)，无遗漏。

4. dependencies_valid = passed
   - TODO 依赖：IMPL-1 无依赖；IMPL-2/3 依赖 IMPL-1；LOCAL-1 依赖 IMPL-1/2；CI-1 依赖 IMPL-1/2 与 LOCAL-1；AB-1 依赖 CI-1；CD-1 依赖 CI-1 与 AB-1。无环，符合 prepare→plan→implement→ci→ab→cd 主线。
   - CI/AB/CD 参数（repo/env/service/suite/metric/traffic/strategy）均落入对应 TODO.params。

5. policy_preserved = passed
   - constraints 完整保留任务给出的 11 条约束；protected_paths 与 allowed_paths 按任务范围固化，未擅自放宽或收窄。

## 结论

五项门禁全部通过，产出 plan.json / plan.md / input.json / source-files.json / gate.json，随后原子发布 result.json（conclusion=succeeded，plan_action=created，invalidated_nodes 为空）。
