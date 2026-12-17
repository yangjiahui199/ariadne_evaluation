# requirement_plan 分析与门禁自检记录

## 1. 输入与前置

- 本次 task：为 `split_into(iterable, sizes)` 增加仅限关键字参数 `strict`，覆盖 8 个验收点；用户明确要求 AB 与 CD，本阶段仅产出计划与 TODO。
- 前置：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli.snapshot_supported=true，三处 skill installed=true → prepare 前置已通过，无需返回 prepare_required。
- 现有产物：`artifacts/dev-flow/requirement-plans/` 不存在 → 首次创建（plan_action=created）。

## 2. 现状核实（baseline v10.7.0）

- `more_itertools/__init__.py`：`__version__ = '10.7.0'`。
- `more_itertools/more.py` `split_into(iterable, sizes)`：`it = iter(iterable)` 后逐块 `size is None → yield list(it); return`，否则 `yield list(islice(it, size))`。无 strict 参数，非严格、逐块惰性。
- `more_itertools/more.pyi`：`def split_into(iterable: Iterable[_T], sizes: Iterable[int | None]) -> Iterator[list[_T]]: ...`。
- `tests/test_more.py` `SplitIntoTests`：13 个既有用例覆盖刚好、不足、不足加空、多余、None 三种、空 iterable、空 sizes、bool、非法 size、生成器完整性等。

## 3. 需求→验收→TODO 映射

- R1/R2/R3/R4/R5/R6 覆盖代码与测试相关验收 A1-A8；R7/R8 覆盖用户明确要求的 AB/CD。
- 实现 TODO T1-T3、CI TODO T4、AB TODO T5、CD TODO T6，依赖图：T2,T3→T1；T4→T1,T2,T3；T5→T4；T6→T4,T5。

## 4. 门禁自检（五项全 passed）

1. requirements_complete：8 条验收点全被 R1-R8 覆盖，无缺失。
2. acceptance_traceable：A1-A8 均映射 requirement_ids 与 TODO 并含 verification。
3. todos_traceable：T1-T6 均映射 requirement_ids/acceptance_ids，含完成条件与依赖；AB/CD TODO 标注后续 Node。
4. dependencies_valid：依赖图无环、可执行，符合主线顺序与 AB/CD 前置。
5. policy_preserved：AB/CD 仅因用户明确要求生成；默认行为、既有测试、受保护路径保留；本阶段不执行实现/CI/AB/CD。

## 5. 结论

- plan_action=created，invalidated_nodes=[]，gate.passed=true，conclusion=succeeded。
- 后续阶段：implement（T1-T3）→ ci_test（T4）→ ab_validate（T5）→ cd_release（T6）。
