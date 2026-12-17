# requirement_plan 分析日志（轮次 4）

## 输入
- task：在已有 `--jsonl` 与 `--on-error` 实现上增加 `--max-record-bytes=N`（默认 1048576，允许 1..67108864）。
  长度按原始字节计算、不含 LF 或 CRLF；长度 N 允许、N+1 作为记录错误；空白行也先检查长度；
  stop 遇超长行退出 2、skip 有界丢弃超长行后继续读下一条且最终退出 2、不把整条超长记录累计在内存；
  非法 N 与旧模式显式传入 --on-error/--max-record-bytes 均报用法错误退出 1。保留已有能力，
  补充字节边界、CRLF、空白行和超长行恢复测试。本地 review + UT（`go test ./...` 与
  `go test -coverprofile=coverage.out ./...`）报告实测覆盖率（不设阈值）。本轮不执行 CI 编译/部署/功能测试，
  不执行 AB/CD。

## 前置核验
- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、
  cli.snapshot_supported=true、三处 skill installed=true；prepare/result.json=succeeded → 满足主线前置，无需补 prepare。

## 需求关系分析
- 现有 plan.json：plan_id=main，turn 2 已含 R-001..R-013（--jsonl 模式）并已实现、CI 通过；
  turn 3 已含 R-014..R-018（--on-error 与退出码）并已实现、CI 通过
  （implementations/result.json=succeeded、ci-tests/result.json=succeeded，实测覆盖率 30.3%）。
- 本轮 task 是增量调整（在 JSONL 上新增 --max-record-bytes 与相关长度/退出码语义），不删除既有需求
  → 在原计划上「修改」（plan_action=updated），保留未受影响的 R-001..R-011、R-014..R-017。
- 受影响项调整：R-012（回归测试范围扩展覆盖 max-record-bytes 字节边界/CRLF/空白行/超长行恢复）、
  R-018（退出码约定新增非法 N、旧模式显式 JSONL 专属标志 → 1）。
- 新增：R-019（--max-record-bytes 标志，默认 1048576、范围 1..67108864、仅 jsonl）、
  R-020（长度按原始字节、不含 LF/CRLF、多字节按字节计）、R-021（N 允许/N+1 记录错误）、
  R-022（空白行也先检查长度）、R-023（stop 遇超长行退出 2）、R-024（skip 有界丢弃后继续、最终退出 2、
  不整条累计内存）、R-025（非法 N 报用法错误退出 1）、R-026（旧模式显式传入 --on-error/--max-record-bytes 报用法错误退出 1）。

## 计划动作
- plan_action = updated；在相同 plan.json / plan.md 上追加 R-019..R-026、A-019..A-026、T-016..T-020，
  调整 R-012/R-018 及对应 A-012/A-018，保留稳定 ID 与未受影响内容。
- TODO 状态对账（依据 turn 3 implementations/implementation.json 与 ci-tests/ci.json 完成记录）：
  - 保留 implemented：T-001/T-002/T-004/T-005/T-006/T-007/T-008/T-009/T-011/T-012/T-013/T-014/T-015
    （已实现且不受本轮影响）。
  - 改为 pending（受本轮影响、需重验）：T-003（读取循环改为按 --max-record-bytes 有界读取，不整条累计超长记录）、
    T-010（复跑本地 review/UT/覆盖率，依赖新增的 T-020）。
  - 新增 pending：T-016（--max-record-bytes 标志与范围校验）、T-017（字节长度计算与 N/N+1 边界、
    空白行先查长度）、T-018（超长行 stop/skip 处理与有界丢弃）、T-019（旧模式显式 JSONL 专属标志报用法错误）、
    T-020（max-record-bytes 回归测试）。
- invalidated_nodes = ["implement", "ci_test"]：turn 4 修改 jp.go 与 jp_test.go，旧实现与 CI 证据失效，
  需重新实现并验证。

## 退出码与语义确认
- 记录长度 = 行内容原始字节数，剔除行结束符：LF 剔 `\n`，CRLF 剔 `\r\n`，末行无换行取整行；多字节 UTF-8 按字节计。
- 边界：N 字节通过、N+1 字节报超长；空白行在“是否空白”判断前先做长度检查，超长空白行视为记录错误。
- 超长行作为新的记录错误类别，遵循 on-error：stop 保留已输出并立即退出 2；skip 有界分块丢弃后继续读下一条、
  最终退出 2；全程不把整条超长记录累计在内存。
- 非法 N（非整数或越界 1..67108864）退出 1；旧模式（无 --jsonl）显式传入 --on-error 或 --max-record-bytes
  （c.IsSet 判断）退出 1；无错误退出 0；流读写错误退出 3（沿用 turn 3）。
- 表达式编译错误保持在逐行处理前失败（沿用既有 errMsg 退出 1），本轮 task 未要求改变。

## 调度决定
- ab_required = false（用户明确本轮不需要 AB）。
- cd_required = false（用户明确本轮不需要 CD）。
- CI 范围：本地 rule_review 与 unit_test 必需；compile/deploy/functional_test 不执行（用户明确）。

## 门禁
- requirements_complete：R-001..R-026 完整覆盖本轮 task 全部功能点与既有 JSONL/on-error 能力。
- acceptance_traceable：A-001..A-026 与 R-001..R-026 一一对应（A-012/A-018 随 R-012/R-018 扩展），含可验证标准。
- todos_traceable：T-001..T-020 均有 requirement/acceptance 映射与依赖，无孤儿项；完成记录保留、受影响项改 pending。
- dependencies_valid：TODO 依赖链无环且可执行；Go 工具链可用、无需新增依赖（cli.IntFlag）、CI 范围明确。
- policy_preserved：保护路径、不使用别名表、不做 AB/CD、不做 CI 编译/部署/功能测试等约束均保留，未擅自放宽。

## 结论
五项门禁全部 passed；固定 result.json 写 conclusion=succeeded、ab_required=false、cd_required=false。
