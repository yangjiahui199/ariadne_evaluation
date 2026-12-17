# requirement_plan 分析日志（轮次 5）

## 输入
- task：完善已有 JSONL 实现的自动回归测试。启动真实 JP 子进程，写入第一条完整记录后保持 stdin 开启，
  验证此时已经能读到首条输出；再验证 skip 模式遇到超长行后能处理下一条正常记录、正确报告物理行号并退出 2。
  测试输入、子进程管理和超时自行实现；测试程序由 UT 在临时目录准备，及时清理子进程和临时文件。
  保留原测试套件和旧模式，不删除失败断言来获得通过；发现本次需求的缺陷时修复。
  本地 review + UT（`go test ./...` 与 `go test -coverprofile=coverage.out ./...`）报告实测覆盖率（不设阈值）。
  本轮不执行 CI 编译/部署/功能测试，不执行 AB/CD。

## 前置核验
- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、
  cli.snapshot_supported=true、三处 skill installed=true；prepare/result.json=succeeded → 满足主线前置，无需补 prepare。
- turn 4 完成记录：implementations/result.json=succeeded、implementations/implementation.json 中 R-001..R-026 与
  T-001..T-020 全部 implemented；ci-tests/result.json=succeeded、ci-tests/ci.json 中 rule_review 与 unit_test passed，
  实测语句覆盖率 39.4%（processJSONL 95.2%、readRecordLine 82.1%），compile/deploy/functional_test not_run。

## 需求关系分析
- 现有 plan.json：plan_id=main，含 R-001..R-026（turn 2 --jsonl、turn 3 --on-error、turn 4 --max-record-bytes），
  均已实现并 CI 通过。
- 本轮 task 是增量调整：在已实现的 JSONL 实现上「完善」回归测试，重点强化真实子进程流式输出测试与
  skip 超长行恢复测试，并新增子进程/临时文件治理与「不删除失败断言、发现缺陷时修复」约束
  → 在原计划上「修改」（plan_action=updated），保留未受影响的 R-001..R-011、R-013..R-026。
- 受影响项调整：R-012（回归测试范围扩展覆盖真实子进程流式输出、skip 超长行恢复、子进程/临时文件治理），
  对应 A-012 同步扩展。
- 新增：R-027（真实子进程流式输出回归测试）、R-028（skip 模式超长行恢复回归测试）、
  R-029（测试子进程与临时文件治理）、R-030（保留原测试套件与旧模式、发现缺陷时修复）。

## 现状核对（相对本轮要求）
- jp_test.go 已有 TestCLIJSONLStreamsFromStdin（真实子进程 + stdin 保持开启 + 5s 读超时 + 关闭 stdin 后等待），
  覆盖了 R-027 的主体行为；但临时构建目录用 os.MkdirTemp 且未注册清理，超时分支未回收子进程/goroutine，
  失败路径可能泄漏子进程 → 需按 R-029 强化（临时目录准备与清理、失败/超时回收子进程、读写/等待有界超时）。
- jp_test.go 已有 TestProcessJSONLMaxRecordBytesOverlongSkip（进程内）与 TestCLIMaxRecordBytesOverlongSkipRecovery
  （子进程，skip + 超长行 + 下一条正常记录 + 物理行号 + 退出 2），覆盖 R-028 的行为；本轮按要求保留并核验，
  不删除既有断言。
- 旧模式回归测试（TestCLIOldMode*）已存在，按 R-030 保留不动。
- 上述强化均不改动既有能力语义；若强化测试暴露实现缺陷，由 implement 阶段修复 jp.go 并补回归（R-030）。

## 计划动作
- plan_action = updated；在相同 plan.json / plan.md 上追加 R-027..R-030、A-027..A-030、T-021..T-024，
  调整 R-012/A-012，保留稳定 ID 与未受影响内容。
- TODO 状态对账（依据 turn 4 implementations/implementation.json 与 ci-tests/ci.json 完成记录）：
  - 保留 implemented：T-001..T-009、T-011..T-020（turn 2/3/4 已完成且不受本轮影响）。
  - 对账为 implemented（turn 4 已完成）：T-003、T-016、T-017、T-018、T-019、T-020（plan.json 中此前仍为
    turn 4 计划期的 pending 状态，现据完成记录纠正）。
  - 改为 pending（受本轮影响、需复跑）：T-010（本地 review/UT/覆盖率，依赖改为 T-021..T-024）。
  - 新增 pending：T-021（真实子进程流式输出测试强化）、T-022（skip 超长行恢复测试强化）、
    T-023（测试临时目录准备与子进程/临时文件清理治理）、T-024（保留原套件与旧模式、不删除失败断言、缺陷修复）。
- invalidated_nodes = ["implement", "ci_test"]：turn 5 强化 jp_test.go 并可能修复 jp.go 缺陷，
  旧实现与 CI 证据失效，需重新实现并验证。

## 语义确认
- 真实子进程流式：`exec.Command(jpBinary, "--jsonl", "foo")` + StdinPipe/StdoutPipe；写入首条完整记录
  `{"foo":"first"}\n` 后保持 stdin 开启，用带超时的通道读取断言首行 `"first"\n` 在超时前到达；随后关闭 stdin、
  io.ReadAll 读剩余输出、cmd.Wait 等待退出 0。失败/超时路径须 kill 子进程并回收 goroutine。
- skip 超长行恢复：`--jsonl --on-error=skip --max-record-bytes=10` 输入「N+1 超长行 + N 字节正常记录」，
  断言正常记录输出、stderr 含超长行物理行号（如 `(line 1)`）、退出码 2。
- 治理：jp 测试程序在临时目录构建/准备；测试完成或失败/超时后及时清理子进程与临时文件；读/写/等待有界超时，
  不无限挂起、不残留进程。
- 保留原测试套件与旧模式；不以删除失败断言方式获得通过；发现缺陷则修复实现并保留回归。

## 退出码与调度
- 沿用既有退出码矩阵（0 无错误 / 1 非法选项值与旧模式显式 JSONL 标志 / 2 记录错误含超长 / 3 流错误），
  本轮仅强化测试，不新增退出码语义。
- ab_required = false（用户明确本轮不需要 AB）。
- cd_required = false（用户明确本轮不需要 CD）。
- CI 范围：本地 rule_review 与 unit_test 必需；compile/deploy/functional_test 不执行（用户明确）。

## 门禁
- requirements_complete：R-001..R-030 完整覆盖本轮 task 全部功能点与既有 JSONL/on-error/max-record-bytes 能力。
- acceptance_traceable：A-001..A-030 与 R-001..R-030 一一对应（A-012 随 R-012 扩展；A-027..A-030 新增），含可验证标准。
- todos_traceable：T-001..T-024 均有 requirement/acceptance 映射与依赖，无孤儿项；turn 4 完成记录对账、T-010 复验、
  新增 T-021..T-024 pending。
- dependencies_valid：TODO 依赖链无环且可执行；Go 工具链可用、无需新增依赖（仅标准库 os/exec、bufio、time 等）、CI 范围明确。
- policy_preserved：保护路径、不使用别名表、不做 AB/CD、不做 CI 编译/部署/功能测试、保留原套件与旧模式等约束均保留，未擅自放宽。

## 结论
五项门禁全部 passed；固定 result.json 写 conclusion=succeeded、ab_required=false、cd_required=false。
