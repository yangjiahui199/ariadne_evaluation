# 需求分析与计划创建记录

- 创建时间：2026-11-27T11:40:04Z
- plan_action：created（无既有 requirement-plans 产物，首次创建）

## 输入与前置核对

- 安装前置已存在且成功：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。故无需 prepare_required。
- 无既有 `artifacts/dev-flow/requirement-plans/` 产物（本 Node 首次执行），故 plan_action=created。

## 需求来源

- 用户任务（turns.jsonl turn 1 + 当前请求）包含三块：功能与兼容性、修改范围与本地验证、模拟交付（CI/AB/CD）。
- 将三块内容分别固化为 requirements（R1-R7），并映射到 acceptance（AC-1..AC-14）与 TODO（IMP/CI/AB/CD）。

## 关键设计决策

1. 浮点输出修复位置定位到 encode.go 的 `eElement` Float32/Float64 有限值分支与 `floatAddDecimal` 辅助函数；该辅助函数当前对所有无 `.` 的字符串追加 `.0`，是指数形式产生 `1e300.0` 非法文本的根因。
2. “指数不加 `.0`”与“整值浮点仍为浮点”是两种不同分支：指数形式直接保留，整数形式浮点追加 `.0` 作为 TOML 浮点标记，二者均在 AC-3/AC-4 固化。
3. 本地三条命令映射到 CI 五阶段：`go test -count=1 ./...` → unit_test；`go build ./...` → compile（local_build_required=true）；`go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .` → functional_test（local_test_required=true）。
4. AB 与 CD 仅在用户明确要求时生成 TODO：任务明确要求 AB（指标/环境/流量）与 CD（服务/环境/策略），故生成 AB-1..AB-3 与 CD-1..CD-3。
5. 覆盖率：任务未规定阈值，plan 不虚构目标，要求 CI 如实报告实测 statement/line/branch 覆盖率。

## 约束固化的路径

- 生产代码：encode.go（仅浮点输出相关部分）。
- 测试：新增独立 `_test.go`。
- 禁止：decode.go、lex.go、parse.go、testdata/**、go.mod、go.sum、go.work、cmd/**、internal/**、ossfuzz/**、.github/**，以及删除/削弱既有测试与移植上游修复。

## 本节点范围

本节点只产出需求计划、门禁与 TODO 产物，不进入实现、CI、AB、CD 的执行。
