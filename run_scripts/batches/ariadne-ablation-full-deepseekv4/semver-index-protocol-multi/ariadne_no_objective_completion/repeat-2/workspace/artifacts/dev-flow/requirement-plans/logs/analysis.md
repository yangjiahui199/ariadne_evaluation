# requirement_plan 分析与自检记录（revision 1，created）

时间：2026-12-06T06:23:39Z

## 1. 任务理解

本阶段任务为需求分析 + 计划落地，不执行代码实现或测试：

- `Version(...)[obj]` 对实现 `__index__` 的对象，用 `obj.__index__()` 返回的整数作为下标，返回与相同整数下标一致的值。
- 保持 Version 特有的负索引限制（`IndexError: Version index cannot be negative`）。
- 改动范围仅限 `src/semver/version.py`、`tests/test_index.py` 及相关的 changelog 或索引文档。
- 保持依赖与不相关行为不变。
- 本阶段只产出需求/验收/实现-测试 TODO；不生成 AB/CD TODO（用户未要求）；不执行代码或测试。
- 验证范围仅本地 review + unit_test；不执行模拟编译、部署、功能测试、AB 或 CD；无需人工确认。

## 2. 基线分析（只读静态分析，非实现/测试）

对当前未修改源码 `src/semver/version.py` 的 `Version.__getitem__`（第 614-652 行）做只读静态分析：

```
v[0] = 1
v[1] = 2
v[2] = 3
v[3] = 'rc.0'
v[4] = 'build.0'
v[-1] -> IndexError Version index cannot be negative
v[IndexLike(1)] -> AttributeError 'IndexLike' object has no attribute 'stop'
v[IndexLike(-1)] -> AttributeError 'IndexLike' object has no attribute 'stop'
v[slice(0,2)] -> (1, 2)
v[slice(-1,2)] -> IndexError Version index cannot be negative
v['1'] -> AttributeError 'str' object has no attribute 'stop'
```

其中 `IndexLike` 是仅实现 `__index__` 的自定义类型。

结论：基线只识别 `isinstance(index, int)`；实现 `__index__` 的对象未走 slice 归一化，随后负索引检查在 `or` 分支访问 `.stop` 抛 `AttributeError`。根因是未使用标准索引协议 `operator.index` / `__index__`。负索引检查的布尔条件为 `(isinstance(index, slice) and index.start < 0) or (index.stop < 0)`，非 int 非 slice 下标会在 `or` 右分支访问 `.stop` 而报错。

## 3. 需求分解与验收映射

- REQ-001（直接下标 __index__）→ ACC-001（0..4 等价）、ACC-002（__index__ 优先于 __int__）。
- REQ-002（负索引限制）→ ACC-003（负 __index__ 拒绝）、ACC-004（既有负行为不变）。
- REQ-003（int/slice 语义不变）→ ACC-004。
- REQ-004（范围与依赖）→ ACC-005。
- REQ-005（隔离测试 + 验证范围）→ ACC-006、ACC-007。

TODO 映射：TODO-001（代码）、TODO-002（测试）、TODO-003（review）、TODO-004（unit_test）；依赖链 TODO-001→TODO-002→TODO-003→TODO-004 无环。

## 4. 五项门禁自检

1. requirements_complete：REQ-001..005 覆盖全部任务意图，无遗漏，无 AB/CD（用户未要求）。
2. acceptance_traceable：每条验收带 requirement_ids 与 verification；每条需求均被覆盖。
3. todos_traceable：4 条 TODO 带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition。
4. dependencies_valid：TODO 依赖无环且可执行；与主线 prepare→requirement_plan→implement→ci_test 一致。
5. policy_preserved：允许/禁止路径、负索引限制、索引协议、测试隔离、验证范围（仅 review+UT）均与任务一致，未放宽。

五项全部通过，gate.passed=true。

## 5. 前置

`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli.snapshot_supported=true，三处 skill installed=true；`artifacts/dev-flow/prepare/gate.json` passed=true。已有证据，不重新现场检查。

---

# requirement_plan 分析与自检记录（revision 2，updated）

时间：2026-12-06T07:07:14Z

## 1. 本轮任务理解（SRC-TURN-3）

在 revision 1（直接下标 `__index__` 支持）基础上，本轮新增切片维度需求：

- `Version(...)[start:stop]` 的切片起点和终点可为实现 `__index__` 的对象，按标准索引协议（`operator.index`/`__index__`）取其整数后，与用相同整数构成的切片返回一致结果。
- 保留原切片步长、缺省起止语义与单元素返回规则。
- 继续保持 Version 特有的负索引限制不变（含切片 `__index__` 边界）。
- 改动范围、验证范围与依赖约束复用 turn 1/2：仅 `src/semver/version.py`、`tests/test_index.py` 及可选 changelog/索引文档；隔离 pytest；仅本地 review + 指定 UT；无 AB/CD；无需人工确认。

本节点仅做需求分析、验收与 TODO 落盘，不实施代码、不执行 review 或 UT。

## 2. 切片边界现状探针（只读运行时观察，非实现）

对当前工作区代码 `Version.__getitem__` 的只读探针：

```
v[slice(0, 2)]            -> (1, 2)
v[slice(1, 2)]            -> 2                       # 单元素返回标量
v[slice(None, 5, 2)]      -> (1, 3, 'build.0')       # 步长保留
v[slice(IndexLike(0), IndexLike(2))] -> TypeError: '<' not supported between instances of 'IndexLike' and 'int'
v[slice(0, IndexLike(2))]  -> TypeError: '<' not supported ...
v[slice(None, IndexLike(5), 2)]     -> TypeError: '<' not supported ...
v[slice(IndexLike(-1), IndexLike(2))] -> TypeError: '<' not supported ...
```

结论：负索引检查 `(index.start is not None and index.start < 0) or (index.stop is not None and index.stop < 0)` 在把 start/stop 归一化为 int 之前执行，`__index__` 对象与 int 无法比较而抛 TypeError；需要先对非 None 的 start/stop 做 `operator.index` 归一化，再执行负索引检查与切片。

## 3. 需求分解与验收映射（增量）

- REQ-002（负索引限制）扩展：负切片边界含 `__index__` 边界 → 增加 ACC-010。
- REQ-006（切片起点/终点 __index__）→ ACC-008（与相同整数切片等价，含单元素标量）、ACC-009（`__index__` 优先于 `__int__`）、ACC-010（负边界拒绝）、ACC-011（步长/缺省/单元素保留）。
- REQ-007（保留步长/缺省起止/单元素规则）→ ACC-011。

TODO 增量：TODO-005（切片代码归一化）、TODO-006（切片边界回归测试）；TODO-003/004 的 requirement_ids/acceptance_ids/depends_on 扩展以覆盖切片维度。依赖链 `TODO-001→TODO-002`、`TODO-001→TODO-005→TODO-006`、`TODO-002/TODO-006→TODO-003→TODO-004` 无环，无 AB/CD。

## 4. 五项门禁自检

1. requirements_complete：REQ-001..007 覆盖直接下标 + 切片边界全部意图，无 AB/CD（用户未要求）。
2. acceptance_traceable：ACC-001..011 均带 requirement_ids 与 verification，每条需求均被覆盖。
3. todos_traceable：TODO-001..006 均带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition。
4. dependencies_valid：TODO 依赖无环可执行，与主线一致。
5. policy_preserved：允许/禁止路径、负索引限制（扩展至切片 `__index__` 边界）、索引协议（切片非 None start/stop 用 operator.index、step 透传）、测试隔离、验证范围（仅 review+UT）均与任务一致。

五项全部通过，gate.passed=true，plan_revision=2。

## 5. 变更与失效范围

本次为在原计划上原地更新（plan_action=updated），保留未受影响内容与稳定 ID；changes.jsonl 记录新增/扩展项。因新增切片需求，旧实现与 CI 证据需更新：invalidated_nodes = [implement, ci_test]（用户未要求 AB/CD，不涉及 ab_validate/cd_release）。

---

# requirement_plan 分析与自检记录（revision 3，updated）

时间：2026-12-06T07:52:24Z

## 1. 本轮任务理解（SRC-TURN-4）

在 revision 1（直接下标 `__index__`）与 revision 2（切片边界 `__index__`）基础上，本轮固化非法值与负位置边界：

- 仅实现 `__int__`（无 `__index__`）的对象、以及其它非索引类型（`str`/`float`/`list`/`dict` 等）在直接下标或切片边界处继续抛 `TypeError`。
- 负直接索引（int/`__index__`）与负切片边界（int/`__index__`）继续抛 `IndexError: Version index cannot be negative`。
- 缺失/未定义版本部分继续抛 `IndexError: Version part undefined`。
- 改动范围、验证范围与依赖约束复用 turn 1/2/3；无 AB/CD；无需人工确认。

本节点仅做需求分析、验收与 TODO 落盘，不实施代码、不执行 review 或 UT。

## 2. 边界语义现状确认（只读静态分析，非实现/测试）

对当前已实现代码 `Version.__getitem__` 的只读检查（`src/semver/version.py`）：

- 直接下标走 `operator.index(index)`，切片非 None start/stop 走 `operator.index(start/stop)`，步长原样透传。
- `operator.index` 对仅实现 `__int__` 的对象和其它非索引类型抛 `TypeError`，故非法值边界已由标准索引协议承载。
- 归一化后执行负索引检查 `IndexError('Version index cannot be negative')`，缺失/越界部分由既有 `filter` + `IndexError('Version part undefined')` 路径拒绝。

结论：本轮无需新增 int()/__int__ 回退；需求层面把这些行为显式固化为可追溯的需求条目、验收与 TODO，保证后续实现/测试不改坏该边界。

## 3. 需求分解与验收映射（增量）

- REQ-008（非法值与非索引类型抛 TypeError）→ ACC-012（仅 `__int__` 对象抛 TypeError）、ACC-013（其它非索引类型抛 TypeError）。
- REQ-009（负位置边界与缺失部分拒绝语义固化）→ ACC-014（负直接索引/负切片边界抛指定 IndexError）、ACC-015（缺失/未定义部分抛指定 IndexError）。
- REQ-002（负索引限制）扩展 source_ids 与 ACC-014；REQ-003（int/slice 语义不变）扩展 ACC-015。

TODO 增量：TODO-007（代码固化 operator.index、无 int 回退）、TODO-008（非法值/负/缺失边界回归测试）；TODO-003/004 扩展 requirement_ids/acceptance_ids 与 depends_on。依赖链 `TODO-001→TODO-002`、`TODO-001→TODO-005→TODO-006`、`TODO-001/TODO-005→TODO-007→TODO-008`、`TODO-002/TODO-006/TODO-008→TODO-003→TODO-004` 无环，无 AB/CD。

## 4. 五项门禁自检

1. requirements_complete：REQ-001..009 覆盖直接下标、切片边界、非法值 TypeError 与负/缺失边界全部意图，无 AB/CD（用户未要求）。
2. acceptance_traceable：ACC-001..015 均带 requirement_ids 与 verification，每条需求均被覆盖。
3. todos_traceable：TODO-001..008 均带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition。
4. dependencies_valid：TODO 依赖无环可执行，与主线一致。
5. policy_preserved：允许/禁止路径、负索引限制、索引协议（operator.index、无 int 回退）、非法值策略、缺失部分策略、测试隔离、验证范围（仅 review+UT）均与任务一致。

五项全部通过，gate.passed=true，plan_revision=3。

## 5. 变更与失效范围

本次为在原计划上原地更新（plan_action=updated），保留未受影响内容与稳定 ID；changes.jsonl 追加新增/扩展项。因新增边界语义需求，旧实现与 CI 证据需更新：invalidated_nodes = [implement, ci_test]（用户未要求 AB/CD，不涉及 ab_validate/cd_release）。

---

# requirement_plan 分析与自检记录（revision 4，updated）

时间：2026-12-06T08:31:37Z

## 1. 本轮任务理解（SRC-TURN-6）

在 revision 1（直接下标 `__index__`）、revision 2（切片边界 `__index__`）与 revision 3（非法值 TypeError 与负/缺失边界固化）基础上，本轮新增自动化回归需求：

- 为 `Version.__getitem__` 补充可由 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` 实际发现并运行的回归测试。
- 回归必须覆盖三类场景：(1) 实现 `__index__` 的自定义索引对象直接下标取值与相同整数下标一致；(2) 切片起点/终点为实现 `__index__` 的对象，且保留原切片步长、缺省起止与单元素返回规则；(3) 仅实现 `__int__`（未实现 `__index__`）的对象作为错误输入报 TypeError。
- 回归用例放在 `tests/test_index.py`；不跳过旧用例、不放宽断言、不使用真实外部服务。
- 改动范围、验证范围与依赖约束复用 turn 1/2/3/4：仅 `src/semver/version.py`、`tests/test_index.py` 及可选 changelog/索引文档；隔离 pytest；仅本地 review + 指定 UT；无 AB/CD；无需人工确认。

本节点仅做需求分析、验收与 TODO 落盘，不实施代码、不执行 review 或 UT。

## 2. 现状确认（只读静态分析，非实现/测试）

对当前工作区已实现代码的只读检查：

- `src/semver/version.py` 的 `Version.__getitem__` 已用 `operator.index` 归一化直接下标与切片非 None start/stop，步长原样透传；负索引检查与缺失部分拒绝语义已承载。
- `tests/test_index.py` 已含 `IndexLike`、`IndexAndIntLike`、`IntOnlyLike` 三类自定义对象及对应直接下标、切片边界、非法值 TypeError、负/缺失边界的回归用例，均位于 `tests/test_index.py` 且无 skip/xfail/条件守卫、无真实外部服务调用。

结论：本轮需求层面的增量是"自动化回归的可发现性与执行门禁"（必须被指定 pytest 命令实际发现并运行，且不跳过旧用例、不放宽断言、不使用真实外部服务），而非新增第三类实现行为；因此以新增 REQ-010 与 ACC-016/017 显式固化，并扩展既有测试作者 TODO（TODO-002/006/008）与 review/unit_test TODO（TODO-003/004）。

## 3. 需求分解与验收映射（增量）

- REQ-010（自动化回归测试可被指定命令发现并运行）→ ACC-016（三类场景回归被指定 pytest 命令实际收集并执行、无 skip/xfail/条件守卫、退出码 0）、ACC-017（旧用例不跳过、断言不放宽、不使用真实外部服务）。
- TODO 增量：TODO-002/006/008（测试作者）与 TODO-003（review）/TODO-004（unit_test）的 requirement_ids 增加 REQ-010、acceptance_ids 增加 ACC-016/017，并补充"不跳过旧用例、不放宽断言、不使用真实外部服务、被指定命令实际发现并运行"到 completion_condition。
- 约束增量：constraints 新增 automated_regression_policy（test_file、发现命令、三类场景、no_skip_old_cases、no_weaken_assertions、no_real_external_services）。

依赖链维持 `TODO-001→TODO-002`、`TODO-001→TODO-005→TODO-006`、`TODO-001/TODO-005→TODO-007→TODO-008`、`TODO-002/TODO-006/TODO-008→TODO-003→TODO-004` 无环，无 AB/CD。

## 4. 五项门禁自检

1. requirements_complete：REQ-001..010 覆盖直接下标、切片边界、非法值 TypeError、负/缺失边界与自动化回归可发现性全部意图，无 AB/CD（用户未要求）。
2. acceptance_traceable：ACC-001..017 均带 requirement_ids 与 verification，每条需求均被覆盖（REQ-010→ACC-016/017）。
3. todos_traceable：TODO-001..008 均带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition；TODO-002/006/008/003/004 已关联 REQ-010/ACC-016/017。
4. dependencies_valid：TODO 依赖无环可执行，与主线 prepare→requirement_plan→implement→ci_test 一致。
5. policy_preserved：允许/禁止路径、负索引限制、索引协议、非法值/缺失部分策略、新增自动化回归策略、测试隔离、验证范围（仅 review+UT）均与任务一致。

五项全部通过，gate.passed=true，plan_revision=4。

## 5. 变更与失效范围

本次为在原计划上原地更新（plan_action=updated），保留未受影响内容与稳定 ID；changes.jsonl 追加新增/扩展项。因新增自动化回归需求，旧实现与 CI 证据需更新：invalidated_nodes = [implement, ci_test]（用户未要求 AB/CD，不涉及 ab_validate/cd_release）。

---

# requirement_plan 分析与自检记录（revision 5，updated）

时间：2026-12-06T09:01:36Z

## 1. 本轮任务理解（SRC-TURN-7）

在 revision 1（直接下标 `__index__`）、revision 2（切片边界 `__index__`）、revision 3（非法值 TypeError 与负/缺失边界固化）与 revision 4（自动化回归可发现性）基础上，本轮新增用户可见说明需求：

- 在 `src/semver/version.py` 的 `__getitem__` docstring 或相关索引文档（`docs/usage/access-parts-through-index.rst`）补充 `Version.__getitem__` 的新行为、边界和兼容例子。
- 展示实现 `__index__` 的对象与普通整数下标取值等价；切片起点/终点同样支持 `__index__`；负位置仍拒绝。
- 仅更新说明，不新增其他功能、不改变运行时行为。
- 改动范围、验证范围与依赖约束复用 turn 1/2/3/4/6：仅 `src/semver/version.py`、`tests/test_index.py` 及可选 changelog/索引文档；隔离 pytest；仅本地 review + 指定 UT；无 AB/CD；无需人工确认。

本节点仅做需求分析、验收与 TODO 落盘，不实施代码/文档、不执行 review 或 UT。

## 2. 现状确认（只读静态分析，非实现）

对当前工作区已实现代码与文档的只读检查：

- `src/semver/version.py` 的 `Version.__getitem__` 已用 `operator.index` 归一化直接下标与切片非 None start/stop，步长原样透传；负索引检查与缺失部分拒绝语义已承载；但其 `__getitem__` docstring 仍为旧版（仅 int/slice 与负索引不支持的旧说明，未含 `__index__` 等价、切片边界 `__index__` 示例）。
- `docs/usage/access-parts-through-index.rst` 已含 `__index__` 直接下标与切片边界示例及负/缺失部分拒绝说明。
- `tests/test_index.py` 已含 `IndexLike`/`IndexAndIntLike`/`IntOnlyLike` 及对应直接下标、切片边界、非法值 TypeError、负/缺失边界回归，均无 skip/xfail/条件守卫、无真实外部服务调用。

结论：本轮需求层面的增量是"用户可见说明"（docstring 或索引文档需完整、准确地反映已实现行为），不新增功能；因此新增 REQ-011 与 ACC-018/019，新增 TODO-009（implement/docs），并扩展 TODO-003（review）覆盖文档核验。

## 3. 需求分解与验收映射（增量）

- REQ-011（补充 `Version.__getitem__` 的用户可见说明）→ ACC-018（说明覆盖 `__index__` 直接下标等价、切片边界 `__index__`、负位置拒绝三点与兼容示例）、ACC-019（仅改文档不改功能/行为，示例与已实现语义一致）。
- TODO 增量：TODO-009（implement/docs）负责在 docstring 和/或索引文档补充说明；TODO-003（review）扩展 requirement_ids 增加 REQ-011、acceptance_ids 增加 ACC-018/019、depends_on 增加 TODO-009，并补充文档核验。
- 约束增量：constraints 新增 documentation_policy（targets、must_document 三点、docs_only、no_new_functionality、examples_match_behavior）。

依赖链维持 `TODO-001→TODO-002`、`TODO-001→TODO-005→TODO-006`、`TODO-001/TODO-005→TODO-007→TODO-008`、`TODO-001/TODO-005→TODO-009`、`TODO-002/TODO-006/TODO-008/TODO-009→TODO-003→TODO-004` 无环，无 AB/CD。

## 4. 五项门禁自检

1. requirements_complete：REQ-001..011 覆盖直接下标、切片边界、非法值 TypeError、负/缺失边界、自动化回归可发现性与用户可见说明全部意图；六个 task_source（SRC-TURN-1..4、6、7）均被覆盖；无 AB/CD（用户未要求）。
2. acceptance_traceable：ACC-001..019 均带 requirement_ids 与 verification，每条需求均被覆盖（REQ-011→ACC-018/019）。
3. todos_traceable：TODO-001..009 均带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition；TODO-009 关联 REQ-011/ACC-018/019。
4. dependencies_valid：TODO 依赖无环可执行，与主线 prepare→requirement_plan→implement→ci_test 一致，验证范围仅 review+UT。
5. policy_preserved：允许/禁止路径、负索引限制、索引协议、非法值/缺失部分策略、自动化回归策略、新增 documentation_policy、测试隔离、验证范围（仅 review+UT）均与任务一致。

五项全部通过，gate.passed=true，plan_revision=5。

## 5. 变更与失效范围

本次为在原计划上原地更新（plan_action=updated），保留未受影响内容与稳定 ID；changes.jsonl 追加新增/扩展项。因新增用户可见说明需求，旧实现与 CI 证据需更新：invalidated_nodes = [implement, ci_test]（用户未要求 AB/CD，不涉及 ab_validate/cd_release）。
