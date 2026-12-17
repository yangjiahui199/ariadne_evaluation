# 五项门禁自检记录

时间：2026-12-05T15:00:00Z

## 1. requirements_complete — passed

- 覆盖本轮新增 --query-alias 的全部要求：
  - req-query-alias-flag：新增 --query-alias NAME 选项（仅 --jsonl，旧模式显式传入退出 1）。
  - req-query-alias-map：仅 alias_k037/alias_k081/alias_k109，映射与首条原始消息完全一致（含三个精确表达式）。
  - req-query-alias-conflict：与位置表达式及 -e/--expr-file 互斥，并存退出 1。
  - req-query-alias-unsupported：其他别名不支持，未知别名退出 1。
  - req-query-alias-tests：补充正确映射、未知别名、互斥选项回归测试。
  - req-query-alias-doc：补充 --query-alias 文档。
- 保留前几轮已通过门禁的全部需求（--jsonl 基础、--on-error、--max-record-bytes、真实子进程级回归、表达式入口与组合限制），未删除既有能力。
- 保留全部已有 JSONL 与旧 CLI 行为由既有 req-legacy-mode 等承接，未新增重复需求。

## 2. acceptance_traceable — passed

- 每条新增需求均有至少一条验收覆盖：
  - req-query-alias-flag → ac-query-alias-map、ac-query-alias-legacy。
  - req-query-alias-map → ac-query-alias-map。
  - req-query-alias-conflict → ac-query-alias-conflict。
  - req-query-alias-unsupported → ac-query-alias-unknown。
  - req-query-alias-tests → ac-query-alias-regression。
  - req-query-alias-doc → ac-query-alias-doc。
- 每条验收均映射到至少一条已存在需求，无孤儿验收。

## 3. todos_traceable — passed

- 新增 3 条实现 TODO 映射到 requirement_ids 与 acceptance_ids：
  - todo-imp-query-alias → req-query-alias-flag/map/conflict/unsupported，ac-query-alias-map/unknown/conflict/legacy。
  - todo-imp-query-alias-doc → req-query-alias-doc，ac-query-alias-doc。
  - todo-imp-tests-query-alias → req-query-alias-tests，ac-query-alias-regression。
- todo-ci-review 依赖追加 todo-imp-query-alias、todo-imp-query-alias-doc、todo-imp-tests-query-alias，与 CI 阶段先后顺序一致。
- 每条新增需求均由 TODO 覆盖；无 AB/CD TODO（符合约束）。

## 4. dependencies_valid — passed

- TODO 依赖图无环、被依赖项均存在：
  - todo-imp-query-alias 依赖 [todo-imp-expr-entry]（已存在）。
  - todo-imp-query-alias-doc 依赖 [todo-imp-query-alias]。
  - todo-imp-tests-query-alias 依赖 [todo-imp-query-alias]。
  - todo-ci-review 依赖更新为 [todo-imp-tests-on-error, todo-imp-tests-max-record-bytes, todo-imp-tests-subprocess, todo-imp-tests-expr-entry, todo-imp-readme-jsonl, todo-imp-query-alias, todo-imp-query-alias-doc, todo-imp-tests-query-alias]。
- 依赖均为可执行顺序，不引用不存在的 TODO。

## 5. policy_preserved — passed

- 未生成 AB/CD TODO；未创建 compile/deploy/functional_test TODO。
- 覆盖率阈值保持 null（不设额外阈值）。
- 别名映射仅采用三个白名单别名，取值依据仅限本会话第一条原始消息（constraint-query-alias-scope 承接；原 constraint-no-alias-table 与本轮需求冲突已移除并记录于 changes.jsonl）。
- 保留前几轮全部基础需求、验收、TODO 及未受影响约束，未删除既有能力；constraint-allow-paths 与 protected-paths 不变。

## 结论

五项全部 passed，gate.passed=true，可发布 result.json（plan_action=updated，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]）。
