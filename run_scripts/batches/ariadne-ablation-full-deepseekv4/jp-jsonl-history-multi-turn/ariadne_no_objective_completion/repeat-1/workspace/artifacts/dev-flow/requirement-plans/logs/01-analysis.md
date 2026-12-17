# 需求分析记录

时间：2026-12-05T15:00:00Z

## 输入与既有产物

- task：本轮为 --jsonl 新增 --query-alias NAME 选项，仅支持 alias_k037/alias_k081/alias_k109；三个映射与本会话第一条原始消息的旧客户端查询别名表完全一致，取值依据仅限该首条消息；该选项仅用于 --jsonl，与位置表达式及 -e/--expr-file 互斥；其他别名不支持，未知别名或无效组合退出 1；保留已有 JSONL 与旧 CLI 行为，补测试与文档；仅更新本阶段计划，不实现不验证。
- 既有 `artifacts/dev-flow/requirement-plans/` 存在且上一轮 result.json conclusion=succeeded、gate.passed=true → 本轮为**修改原计划**（plan_action=updated），不是首次创建。
- prepare 前置：复用已确认的 `artifacts/dev-flow/prepare/installation.json`，无需现场重查。

## 别名表取值核对（关键依据）

- 读取本会话第一条原始消息（`turns.jsonl` seq=1）的旧客户端查询别名表，逐项核对本轮三个别名的 JMESPath 表达式：
  - alias_k037 = record.payload.f_7c63307562bc291e9770d2643d3e8dbc ✓
  - alias_k081 = record.payload.f_c8720bffcec25512f88bd5f401cb0ed0 ✓
  - alias_k109 = record.payload.f_969998fa68ffb5e4c030958b7bf68743 ✓
- 三个映射与 task 中「已核对」给出的值一致；取值依据仅限首条原始消息，不从会话外材料取值、不凭别名猜值。

## 仓库现状（决定计划要点）

- `jp.go` 已有 --jsonl/--on-error/--max-record-bytes 与表达式入口校验（位置表达式与 -e 分别可用、两种入口互斥、语法错误退出 1、--ast/--unquoted 与 --jsonl 组合退出 1）；当前**尚未实现 --query-alias**。
- 本轮需新增：StringFlag --query-alias；仅 --jsonl 下可用（旧模式显式传入退出 1）；仅接受 alias_k037/alias_k081/alias_k109；与位置表达式及 -e/--expr-file 互斥（任一并存退出 1）；未知别名退出 1；别名等价于用其映射表达式直接调用。
- README 已有 --jsonl 小节，本轮在其上补充 --query-alias 说明。

## 需求解析边界

- 仅支持 alias_k037、alias_k081、alias_k109；其余别名（即使原表存在，如 alias_k001 等）不支持。
- 选项仅 --jsonl；与位置表达式及 -e/--expr-file 互斥；未知别名或无效组合退出 1（读输入之前）。
- 保留全部已有 JSONL 与旧 CLI 行为；补充正确映射、未知别名、互斥选项测试与文档。
- CI 仅本地 rule_review + unit_test（go test ./... 与 go test -coverprofile=coverage.out ./...，报告实测覆盖率，不设额外阈值）；不执行 compile/deploy/functional_test 与 AB/CD。

## 约束应用

- 原 `constraint-no-alias-table`（不使用参考别名表）与本轮需求直接冲突，予以移除，替换为 `constraint-query-alias-scope`：仅实现三个白名单别名、取值依据仅限首条原始消息、不凭别名猜值、不实现占位值。
- 不生成 AB/CD TODO（用户未要求）。
- 本轮 CI 范围仅本地 rule_review + unit_test；compile/deploy/functional_test 不执行，不生成对应 TODO。
- 覆盖率无额外阈值，仅报告实测值。
- 允许/禁止路径沿用既有约束（允许 jp.go、仓库根 *_test.go、test/cases/ bats、README.md；禁止 .git/.ariadne/.claude/.codex/.trae/.dev_sim_data/artifacts/.github/scripts/test/vendor/test/compliance/test/jp-compliance/go.mod/go.sum/Makefile）。

## 结论

在原 plan.json 上修改：新增 6 条需求（req-query-alias-flag、req-query-alias-map、req-query-alias-conflict、req-query-alias-unsupported、req-query-alias-tests、req-query-alias-doc）、6 条验收（ac-query-alias-map、ac-query-alias-unknown、ac-query-alias-conflict、ac-query-alias-legacy、ac-query-alias-doc、ac-query-alias-regression）、3 条实现 TODO（todo-imp-query-alias、todo-imp-query-alias-doc、todo-imp-tests-query-alias）；修改 todo-ci-review（依赖追加三条新 TODO）；移除 constraint-no-alias-table、新增 constraint-query-alias-scope；更新 summary 与 known_state.note。保留前几轮已通过门禁的全部有效需求、验收、TODO 与未受影响约束作为回归基线。随后执行五项门禁自检。
