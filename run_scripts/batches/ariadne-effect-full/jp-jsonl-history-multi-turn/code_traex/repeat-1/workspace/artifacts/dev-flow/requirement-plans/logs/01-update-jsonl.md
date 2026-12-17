# requirement_plan 分析日志：新增 --jsonl 需求（updated）

- 时间：2026-11-28T03:05:00Z
- plan_action：updated（在 plan-0001 上追加，未新建计划）

## 1. 输入与语义关系

本轮 task 为新增开发需求（实现 --jsonl 模式），与上一轮「仅确认收到参考表、无开发需求」不同：新增了真实开发需求与验收边界。因此选择「修改」：在原 plan-0001 上追加 requirements/acceptance/todos/constraints，保留 plan_id、created_at 与参考表上下文，不重建计划。

## 2. 前置核验

- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true。已有证据，不重新现场检查。
- 上一轮 requirement-plans/result.json 为 running（已失效）；本轮在完整产物落盘后重新发布 succeeded。

## 3. 现状调研（读取的真实文件）

- jp.go：urfave/cli v1，现有 flags：compact/-c、filename/-f、expr-file/-e、unquoted/-u、ast；runMain 为单文档模式（json.Decoder.Decode 一次 → jmespath.Search → 输出）。
- go.mod：module github.com/jmespath/jp，依赖 urfave/cli v1.22.5、go-jmespath v0.4.0；无需改动。
- Makefile：build=`go build ./...`，test=`make test`（bats + jp-compliance）。
- test/cases/search.bats：既有 CLI 回归用例，作为「保留旧模式」依据。

## 4. 需求分解与映射

将 task 分解为 REQ-001..REQ-009（见 plan.json），对应 ACC-001..ACC-009，并生成 TODO-001..TODO-007：
- implement：TODO-001（--jsonl 开关）、TODO-002（逐行读取+物理行号）、TODO-003（逐行紧凑输出+flush）、TODO-004（表达式只编译一次）、TODO-005（坏 JSON 报错停止）、TODO-006（回归测试）。
- ci_test：TODO-007（本地 review + UT + `go test ./...`/`go test -coverprofile=coverage.out ./...` + 报告实测覆盖率；本轮跳过 compile/deploy/functional_test，不执行 AB/CD）。

## 5. 关键边界说明（供 implement 参考，非硬性代码方案）

- 逐行读取建议用 bufio 类方案，保留物理行号计数器（空白行也计数）。
- 输出用 json.Marshal（紧凑），null 结果为 `null`；每条写完后 flush，保证 stdin 未关闭时即时输出。
- 表达式在循环前解析一次，语法错误在循环前报错退出。
- 坏 JSON 行报错到 stderr 并带物理行号，非零退出并停止。
- 旧模式（单文档）代码路径保持不变。

## 6. 自愈与门禁

五项门禁一次性通过（见 gate.json）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。无需要修复的检查失败。

## 7. 失效范围

invalidated_nodes=["implement","ci_test"]：上一轮「空需求」的实现记录（reused、无代码变更）与 CI 证据已不适用本轮 JSONL 需求，需重新实现与验证。AB/CD 未要求，不做实验与发布。
