# 0001-analysis：首次创建需求计划

## 输入与前置

- task：turn 9 的最终交付请求（本地门禁 + CI + AB + CD + 约束），本 Node 仅完成需求分析与门禁通过。
- prepare 前置：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli 0.2.9、snapshot_supported=true、三处 skill installed=true（未重新现场检查，复用已有证据）。
- 本 workspace 无既有 `artifacts/dev-flow/requirement-plans/` 产物，判定为首次创建（created）。

## 语义分析

- turn 1 为参考别名表（唯一用途：turn 8 的 --query-alias 三别名取值依据，仅引用不复制到产物）。
- turn 2..8 为累计功能需求：JSONL 基础、on-error、max-record-bytes、子进程回归、表达式入口与 README、累计审计、query-alias。
- turn 9 为最终交付：本地门禁（review、go test ./...、go test -coverprofile=coverage.out ./...、make build、make test）+ dev_sim CI（compile→deploy→functional_test）+ AB + CD，均为用户明确要求；不新增功能需求。

## 计划结构

- requirements R-001..R-055、acceptance A-001..A-055、todos T-001..T-014（按 node 区分 implement/ci_test/ab_validate/cd_release）、dependencies D-001..D-006、constraints 固化业务范围/保护路径/CI/AB/CD 参数/模拟与监控约束。
- plan_action=created，invalidated_nodes=[]。

## 五项门禁自检

全部 passed（见 gate.json）。核对：

1. requirements_complete：R-001..R-055 覆盖 turn 2..9 全部有效需求与约束，未把 Router 调度理由当需求，未把 turn 9 的交付验证误写成新功能。
2. acceptance_traceable：55 条验收 1:1 映射，均含 criteria 与 verification。
3. todos_traceable：14 条 TODO 覆盖全部需求，含 node/depends_on/completion_criteria；依赖链与 CI→AB→CD 顺序一致。
4. dependencies_valid：工具链/依赖/CLI/CI/AB/CD 范围可执行。
5. policy_preserved：保护路径、业务范围、模拟-only、不复用旧验证、回归重跑、监控间隔、ab/cd_required 等约束保留。

## 结论

门禁通过，准备原子发布 succeeded 的 result.json（plan_ref/input_ref 固定路径）。
