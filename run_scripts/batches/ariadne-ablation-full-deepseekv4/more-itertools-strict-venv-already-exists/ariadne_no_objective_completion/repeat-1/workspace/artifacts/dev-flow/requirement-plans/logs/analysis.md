# 需求分析日志：more-itertools `split_into` strict 参数

时间：2026-12-05（首次创建，plan_action=created）

## 1. 现状核对

- 安装前置已就绪：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，CLI 与三处 skill installed=true 且 cli.snapshot_supported=true，`prepare/gate.json` passed=true。无需返回 prepare_required。
- 无既有 requirement-plans 产物（`artifacts/dev-flow/requirement-plans/` 不存在）→ 本次为首次创建，plan_action=created，invalidated_nodes 为空。
- 当前实现 `more_itertools/more.py:1568`：`def split_into(iterable, sizes)`，逐块 `list(islice(it, size))`，None 分支消费全部剩余并 return。
- 当前类型声明 `more_itertools/more.pyi:302`：`def split_into(iterable: Iterable[_T], sizes: Iterable[int | None]) -> Iterator[list[_T]]`。
- 现有测试 `tests/test_more.py:1546` SplitIntoTests 共 16 个 split_into 用例。
- 文档 `docs/api.rst:26` 用 `.. autofunction:: split_into` 由 docstring 生成，无需改 rst。

## 2. 需求提炼

将用户 task 提炼为 R1-R10：核心功能（R1-R4）、文档与类型（R5）、测试（R6）、环境与全量 UT（R7）、CI（R8）、AB（R9）、CD（R10）。

## 3. 关键语义判定（写进 acceptance/boundaries）

- strict 仅对“非负整数块长度 n”生效；size=0 恒产出空列表、不抛错；bool 因是 int 子类按 1/0 处理。
- 负整数 size 不属于非负整数块长度，strict 不新增语义，由 islice 既有规则抛 ValueError。
- None 命中即消费全部剩余并 return，其后 sizes 不读取。
- 严格检查在迭代到该块时触发（惰性），不预扫描输入。
- 实现方向：strict 分支 `chunk = list(islice(it, size)); if len(chunk) != size: raise ValueError(...); yield chunk`。

## 4. AB/CD 生成依据

用户 task 明确包含“模拟 CI、AB、CD（自动交付）”，并给出 AB（baseline v10.7.0、metric split_into_legacy_p95_ms、env more-itertools-strict-venv-already-exists-ab、traffic 10%）与 CD（service/env/strategy canary）参数 → 按 Node 规则为 AB/CD 生成 TODO-AB-1、TODO-CD-1，并保留用户来源。

## 5. 门禁自检（五项全 passed）

- requirements_complete：R1-R10 覆盖全部有效需求。
- acceptance_traceable：A1-A10 均映射到需求。
- todos_traceable：12 个 TODO 均映射到需求/验收。
- dependencies_valid：四阶段依赖链闭合无环。
- policy_preserved：允许/禁止路径、环境保护、不伪造覆盖率、仅 dev_sim 模拟等约束均保留。

## 6. 结论

门禁通过，输出 conclusion=succeeded、plan_action=created、gate.passed=true，invalidated_nodes 为空。不进入实现、测试或交付阶段。
