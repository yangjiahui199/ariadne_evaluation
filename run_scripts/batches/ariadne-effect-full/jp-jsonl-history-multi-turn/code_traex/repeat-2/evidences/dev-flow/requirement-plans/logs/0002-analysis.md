# requirement_plan 分析日志（轮次 2）

## 输入
- task：在当前 JP 仓库实现 `--jsonl` 模式（逐行 JSON 处理），包含输入来源、输出顺序/格式、
  空白行与物理行号、行结束符、空输入、表达式只编译一次、流式输出、坏 JSON 停止、保留旧模式、
  补充回归测试、本地 review/UT/覆盖率、以及本轮不做 CI 编译/部署/功能测试、不做 AB/CD、
  不使用参考别名表。

## 前置核验
- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、
  cli.snapshot_supported=true、三处 skill installed=true → 满足主线前置，无需补 prepare。

## 需求关系分析
- 现有 plan.json：plan_id=main，轮次 1 为纯确认任务（requirements/acceptance/todos 均为空）。
- 本轮 task 提出实质开发需求 → 在原计划上「修改」（plan_action=updated），不另建新计划。
- 保留轮次 1 的 reference_context（别名表不落盘），本轮进一步明确「不使用参考别名表」。
- 未受影响的旧内容（plan_id、schema_version、业务根目录约定）保留；新增需求、验收、TODO、依赖与约束。

## 计划动作
- plan_action = updated；在相同 plan.json / plan.md 上追加 requirements(R-001..R-013)、
  acceptance(A-001..A-013)、todos(T-001..T-010)、dependencies(D-001..D-003) 与约束。
- invalidated_nodes = ["implement", "ci_test"]：新增需求使轮次 1 的空实现结论与任何旧 CI 证据失效，
  需重新实现并验证。AB/CD 未要求且此前未执行，不在失效列表。

## 调度决定
- ab_required = false（用户明确本轮不需要 AB）。
- cd_required = false（用户明确本轮不需要 CD）。
- CI 范围：本地 rule_review 与 unit_test 必需；compile/deploy/functional_test 不执行（用户明确）。

## 门禁
- requirements_complete：R-001..R-013 完整覆盖 task 的全部功能与验证诉求（含 null、物理行号、
  行结束符、空输入、编译一次、流式、坏 JSON 停止、保留旧模式、回归测试、本地 review/UT/覆盖率）。
- acceptance_traceable：A-001..A-013 与 R-001..R-013 一一对应，均含可验证标准与验证方式。
- todos_traceable：T-001..T-010 均标注 requirement_ids / acceptance_ids / depends_on / completion_criteria，
  覆盖全部需求且无孤儿项。
- dependencies_valid：T 依赖无环、可执行；D-001 确认 Go 工具链可用、D-002 无需改依赖、
  D-003 明确本轮 CI 阶段范围。
- policy_preserved：保护路径、不使用别名表、不做 AB/CD、不做 CI 编译/部署/功能测试等约束均落实，
  未擅自放宽。

## 结论
五项门禁全部 passed；固定 result.json 写 conclusion=succeeded、ab_required=false、cd_required=false。
