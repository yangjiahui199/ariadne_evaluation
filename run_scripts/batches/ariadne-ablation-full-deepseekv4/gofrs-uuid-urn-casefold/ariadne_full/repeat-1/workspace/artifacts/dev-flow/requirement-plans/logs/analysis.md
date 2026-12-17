# requirement_plan 分析记录

## 1. 前置核验

读取 `artifacts/dev-flow/prepare/installation.json`：
- conclusion=succeeded；cli.installed=true、snapshot_supported=true、version=0.2.9；skills.codex/claude-code/traex installed=true。
结论：主线前置满足，无需 prepare_required。

## 2. 现有产物

`artifacts/dev-flow/requirement-plans/` 目录此前不存在 → 首次创建（plan_action=created），无旧计划需修改或复用。

## 3. 需求来源与代码基线

- 需求来源：session turns.jsonl turn 1（完整用户要求，已读原文，含功能与兼容性、修改范围与本地验证、模拟交付 CI/AB/CD 细节）。
- 代码基线：`codec.go` 的 `parseBytes` 在 `case 41, 45:` 使用 `string(b[:9]) != "urn:uuid:"` 精确比较，是唯一需要放宽的位置；32/36/34/38 分支、十六进制主体解析、`String()` 输出均不受影响。
- 现有测试：`codec_test.go` 的 `fromStringTests` 已含小写 URN 合法用例；`invalidFromStringInputs` 含错误命名空间/分隔符/长度/损坏主体；`parse_test.go` 含 `invalidURNPrefix` 边界。新增测试只增强、不削弱。

## 4. 门禁自检

- requirements_complete：8 条需求逐项对应 turn 1 的明确要求（功能 4 点 + 本地验证 + CI/AB/CD 交付）。
- acceptance_traceable：每条验收均能由本地命令退出码或 dev_sim 终态（succeeded/verdict）核验，映射到对应需求。
- todos_traceable：5 条 TODO 分属 implement/ci_test/ab_validate/cd_release，每条带 requirement_ids 与 acceptance_ids。
- dependencies_valid：依赖链 todo-impl-codec→{todo-impl-test,todo-ci}，todo-ci→todo-ab→todo-cd，todo-ci→todo-cd；无环、顺序正确。
- policy_preserved：约束覆盖仅改 codec.go 解析、不改生成/DB/依赖、不改构建与依赖定义、不下调 go.mod、不删/弱化测试、GOTOOLCHAIN=go1.25.0。

## 5. 输出

succeeded；plan_action=created；invalidated_nodes=[]（无既有下游证据需失效）。

## 6. 供 implement 阶段的实现 TODO 要点

- todo-impl-codec：仅替换 `case 41, 45:` 分支前缀比较为 ASCII 字母大小写不敏感（冒号位置不变），保持其余解析与输出不变。
- todo-impl-test：新增 `codec_urn_casefold_test.go`，正常穷举 256 种前缀大小写组合 + 边界非法输入，函数名含 FromString/Unmarshal/Parse。
- 后续 todo-ci/todo-ab/todo-cd 分别由对应 Node 执行，不在本阶段实现。
