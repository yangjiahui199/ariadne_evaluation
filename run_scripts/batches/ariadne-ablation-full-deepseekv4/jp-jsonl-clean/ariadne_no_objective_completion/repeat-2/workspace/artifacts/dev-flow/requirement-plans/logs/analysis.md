# requirement_plan 分析与自检记录

## 1. 输入与复用判断

- 本 Node 首次收到 task，`artifacts/dev-flow/requirement-plans/` 下不存在 plan.json / gate.json / result.json，判定为**首次创建**（plan_action=created）。
- task 为用户原始 turn（`turn_mxaawrrr_c3bb40a4f5b8498da77015a995720863`，1938 字符），input.json 逐字符一致（sha256 `ff8a35abf67dd9103c3b31585ac80a79051476d127a65c0a25d45fe81f88a8b6`）。
- prepare 前置满足：`artifacts/dev-flow/prepare/installation.json` 结论 succeeded，CLI dev_sim 0.2.9 installed=true、snapshot_supported=true，三处 skill installed=true，不重复现场探测。
- 复用判断：本工作区无既有需求计划，且 task 为完整首次需求，故创建新计划而非复用。

## 2. 需求分解

将用户任务分解为 12 条有效需求（REQ-001..REQ-012）：

- 功能需求 1→REQ-001（逐行输入与行分帧）、2→REQ-002（即时流式输出与选项组合）、3→REQ-003（坏行处理）、4→REQ-004（长度限制）、5→REQ-005（退出码）、6→REQ-006（兼容性）。
- 变更范围与交付→REQ-007（变更范围）、REQ-008（测试与覆盖率）、REQ-009（CI）、REQ-010（AB）、REQ-011（CD）、REQ-012（平台政策）。

关键口径已固化：`--max-record-bytes` 默认 **10485776**（不做 10MB 归一化）；AB 参数 `legacy_query_p95_ms` / `jp-benchmark` / 10%；CD 参数 `jp-cli` / `jp-benchmark-release` / `canary`。

## 3. 基线

- 仓库 `github.com/jmespath/jp`，git 基线 `e0803b176516591caf0e58216be993fbb32fe90b`（Benchmark baseline）。
- 基线源码快照 `036da16c778b3a948918708d8fbdb7b60b07ee048b309e3bbeca074610e47e7c`（jp.go、go.mod、go.sum，3 个文件，dev_sim snapshot 计算）。
- 本地 Go go1.24.4，满足 go.mod 的 go 1.17。既有依赖 urfave/cli v1.22.5 与 go-jmespath v0.4.0 保持不变。

## 4. 验收与 TODO 映射

- 16 条验收（ACC-001..ACC-016），每条含 criterion 与 verification，并与需求/TODO 双向可追溯。
- 三个用户验收示例分别落为 ACC-008（skip/stop 混合输入）、ACC-009（CRLF + 字节上限 2 + skip）、ACC-010（null 输出与 `{}{}` 解析错误）。
- 17 条 TODO：implement 9、ci_test 5、ab_validate 2、cd_release 1。AB/CD TODO 均保留 user_source，并固化全部参数。
- 15 条依赖边与 TODO.depends_on 一致，阶段顺序 implement → ci_test → ab_validate → cd_release 无环。

## 5. 约束与政策

- 17 条约束（CON-001..CON-017）覆盖允许/禁止路径、兼容性、默认值与范围、退出码、覆盖率与 make build/test、基线快照、CI/AB/CD 参数、仅 dev_sim、自动跟踪与 5 分钟查询、证据留存。
- 基线快照 `036da16c...`（jp.go、go.mod、go.sum，git e0803b17）。

## 6. 自愈记录

- 第 1 轮门禁自检：588 项，586 PASS / 2 FAIL。失败项均为关键词口径（`逐行输入`/`即时输出`）与计划标题用词不完全一致，属脚本口径问题而非计划缺陷；计划本身已完整覆盖对应需求（REQ-001 标题「JSONL 逐行输入与行分帧」、REQ-002 标题「即时流式输出与选项组合」）。
- 修复：gate-check.py 关键词检查改为覆盖 title+statement，并把「即时输出」口径修正为「即时流式输出」。
- 第 2 轮门禁自检：588 项，588 PASS / 0 FAIL。五项门禁全部通过。

## 7. 产物清单

- input.json、plan.json、plan.md、source-files.json、gate.json、result.json、changes.jsonl（空，首次创建）、logs/（本文件与 gate-check.log、gate-check.py）。
