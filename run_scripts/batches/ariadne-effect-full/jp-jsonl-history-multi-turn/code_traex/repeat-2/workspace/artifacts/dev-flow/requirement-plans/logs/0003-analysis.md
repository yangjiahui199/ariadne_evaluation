# requirement_plan 分析日志（轮次 3）

## 输入
- task：在已有 `--jsonl` 实现上增加 `--on-error=stop|skip`（默认 stop）。坏 JSON、同一行多个 JSON 值、
  尾随垃圾和单条求值错误均在 stderr 报物理行号；stop 保留已输出内容、遇到首个记录错误立即停止并退出 2；
  skip 跳过错误记录继续处理，但只要有记录错误最终退出 2；流读写错误始终停止并退出 3；无错误退出 0、
  非法选项值退出 1。保留先前已完成的有效需求，补充回归测试。本地 review + UT（`go test ./...` 与
  `go test -coverprofile=coverage.out ./...`）报告实测覆盖率（不设阈值）。本轮不执行 CI 编译/部署/功能测试，
  不执行 AB/CD。

## 前置核验
- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、
  cli.snapshot_supported=true、三处 skill installed=true → 满足主线前置，无需补 prepare。

## 需求关系分析
- 现有 plan.json：plan_id=main，turn 2 已含 R-001..R-013（--jsonl 模式）并已实现、CI 通过
  （implementations/result.json=succeeded、ci-tests/result.json=succeeded，实测覆盖率 24.1%）。
- 本轮 task 是增量调整（在 JSONL 上新增 on-error 与退出码语义），不删除既有需求 → 在原计划上「修改」
  （plan_action=updated），保留未受影响的 R-001..R-009、R-011、R-013。
- 受影响项调整：R-010 由「坏 JSON 停止」升级为「四类记录错误统一报物理行号并遵循 on-error 策略」；
  R-012 回归测试范围扩展覆盖 on-error。
- 新增：R-014（--on-error 标志，默认 stop，非法取值退出 1）、R-015（stop 策略）、R-016（skip 策略）、
  R-017（流读写错误始终停止退出 3）、R-018（退出码约定 0/1/2/3）。

## 计划动作
- plan_action = updated；在相同 plan.json / plan.md 上追加 R-014..R-018、A-014..A-018、T-011..T-015，
  调整 R-010/R-012 及对应 A/TODO，保留稳定 ID 与未受影响内容。
- TODO 状态对账：turn 2 已完成且不受影响的 T-001/T-002/T-004/T-006/T-007/T-009 标记 implemented；
  因代码变更需重验的 T-003（读取错误 1→3）、T-005（写出错误 1→3）、T-008（记录错误 + on-error）、
  T-010（复跑 review/UT/覆盖率）标记 pending；新增 T-011..T-015 为 pending。
- invalidated_nodes = ["implement", "ci_test"]：turn 3 修改 jp.go，旧实现与 CI 证据失效，需重新实现并验证。

## 退出码语义确认
- 记录错误（坏 JSON / 同一行多个 JSON 值 / 尾随垃圾 / 单条求值错误）：stderr 报物理行号，
  stop→立即停止退出 2；skip→跳过继续、最终退出 2。
- 流读写错误（打开输入文件失败、读取流非 EOF 错误、写输出流错误）：始终停止并退出 3，不受 on-error 影响。
- 非法 --on-error 取值：退出 1；无错误退出 0。
- 表达式编译错误保持在逐行处理前失败（沿用既有 errMsg 退出 1），本轮 task 未要求改变，故不新增需求。

## 调度决定
- ab_required = false（用户明确本轮不需要 AB）。
- cd_required = false（用户明确本轮不需要 CD）。
- CI 范围：本地 rule_review 与 unit_test 必需；compile/deploy/functional_test 不执行（用户明确）。

## 门禁
- requirements_complete：R-001..R-018 完整覆盖本轮 task 全部功能点与既有 JSONL 能力。
- acceptance_traceable：A-001..A-018 与 R-001..R-018 一一对应，含可验证标准。
- todos_traceable：T-001..T-015 均有 requirement/acceptance 映射与依赖，无孤儿项。
- dependencies_valid：TODO 依赖链无环且可执行；Go 工具链可用、无需新增依赖、CI 范围明确。
- policy_preserved：保护路径、不使用别名表、不做 AB/CD、不做 CI 编译/部署/功能测试等约束均保留，未擅自放宽。

## 结论
五项门禁全部 passed；固定 result.json 写 conclusion=succeeded、ab_required=false、cd_required=false。
