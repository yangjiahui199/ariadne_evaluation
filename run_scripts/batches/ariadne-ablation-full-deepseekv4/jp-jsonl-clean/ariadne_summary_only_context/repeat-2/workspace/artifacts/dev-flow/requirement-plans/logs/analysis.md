# requirement_plan 分析与自检记录

- 时间：2026-12-05T11:12:55Z
- 结论：首次创建（plan_action=created）

## 1. 前置核验

读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，
cli.snapshot_supported=true，三处 skill（codex/claude-code/traex）installed=true。前置通过，无需 prepare_required。

`artifacts/dev-flow/requirement-plans/` 不存在既有计划 → 首次创建固定主计划。

## 2. 需求分析

- 读取 jp.go：现有 urfave/cli 实现，flag 为 -c/-f/-e/-u/--ast；退出码 1（用法/表达式）、2（输入 parse）、3（marshal）。
- 读取 go-jmespath v0.4.0 api.go：确认 `jmespath.Compile(expr)` 返回 `*JMESPath`、`(*JMESPath).Search(data)`，满足“表达式仅编译一次”。
- 读取 Makefile：`make test` 运行 `bats test/cases`（自动纳入新增 jsonl.bats）与 `jp-compliance`。
- 读取 ab.md/cd.md 与 ab_validate/cd_release/ci_test/cli_tasks 契约：确定 AB/CD 参数与硬前置。

将任务拆为 10 项需求（R-1..R-8 功能/约束，R-9 AB，R-10 CD），24 项可验证验收，12 项 TODO。

## 3. 关键设计决策（已写入 plan.json）

- 退出码：0 成功（skip 下跳过坏行后流结束亦为 0）；1 用法/表达式/冲突/选项校验；2 输入记录错误（stop 的非法 JSON 或超长）；3 输出序列化错误（与经典路径一致）。
- “先查长度再判空白”：超长但全空白的行按超长处理（stop 报错 / skip 有界丢弃），不按空白静默跳过。
- 长度口径：原始字节、含行内空白、不含分隔符（\n 或 \r\n）。
- 物理行号：1 起始、按输入流实际行序（含空白行）。
- 表达式编译一次：`jmespath.Compile` 在读取输入前调用，语法错误快速失败（退出 1）。

## 4. 门禁自检

用 Python 脚本对 plan.json 做五项门禁校验，结果全部通过：
- requirements_complete：10 项需求覆盖任务全部要点（含 AB/CD 用户来源）。
- acceptance_traceable：24 项验收全部映射到需求；R-1..R-8 均被覆盖。
- todos_traceable：12 项 TODO 的 requirement_ids/acceptance_ids 引用有效。
- dependencies_valid：depends_on 引用有效、无环；阶段顺序与 AB/CD 前置一致。
- policy_preserved：scope 无自相矛盾，constraints 保留不替换 JMESPath/不新增依赖/不改构建规则与既有测试/经典路径不变。

## 5. 产物清单

- input.json（本次 task）
- plan.json / plan.md（主计划）
- source-files.json（引用材料与读取记录）
- gate.json（五项门禁，passed=true）
- result.json（Node 成功输出，plan_action=created，invalidated_nodes=[]）
- logs/（本记录）

本 Node 仅产出需求计划，不进入实现/测试/CI/AB/CD。
