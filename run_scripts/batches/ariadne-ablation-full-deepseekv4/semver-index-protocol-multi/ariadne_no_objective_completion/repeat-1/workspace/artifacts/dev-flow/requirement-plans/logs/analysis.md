# requirement_plan 分析与自检记录（revision 1，created）

时间：2026-12-06T05:51:03Z

## 1. 任务理解

本阶段任务为需求分析 + 计划落地，不执行代码实现或测试：

- `Version(...)[obj]` 对实现 `__index__` 的对象，用 `obj.__index__()` 返回的整数作为下标，返回与相同整数下标一致的值。
- 保持 Version 特有的负索引限制（`IndexError: Version index cannot be negative`）。
- 改动范围仅限 `src/semver/version.py`、`tests/test_index.py` 及相关的 changelog 或索引文档。
- 保持依赖与不相关行为不变。
- 本阶段只产出需求/验收/实现-测试 TODO；不生成 AB/CD TODO（用户未要求）；不执行代码或测试。
- 验证范围仅本地 review + unit_test；不执行模拟编译、部署、功能测试、AB 或 CD；无需人工确认。

## 2. 基线探针（只读，非实现/测试）

对当前未修改源码 `src/semver/version.py` 的 `Version.__getitem__` 行为做只读探针：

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

结论：基线只识别 `isinstance(index, int)`；实现 `__index__` 的对象未走 slice 归一化，随后负索引检查访问 `.stop` 抛 `AttributeError`。根因是未使用标准索引协议 `operator.index` / `__index__`。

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

# revision 2（updated，slice 起止 __index__）

时间：2026-12-06T06:30:38Z

## 1. 任务理解

消息 3 在原直接下标 `__index__` 需求之上，新增 slice 起止 `__index__` 归一化：

- slice 的起点与终点若实现 `__index__`，通过其 `__index__()` 归一化为整数后再按原有切片语义处理。
- 保留原切片步长、缺省起止（start/stop 默认值）以及单元素返回规则。
- 延续已有 Version 负索引限制。
- 改动范围、隔离测试依赖、验证范围与消息 1/2 一致：仅限 version.py / test_index.py / changelog / 索引文档；本地 review + 指定 UT；不执行模拟编译/部署/功能测试/AB/CD；无需人工确认。

本节点仅产出/更新需求、验收与实现 TODO，不执行代码实现或测试；复用已有 prepare 安装产物。

## 2. 只读探针（非实现/测试）

对当前工作区（直接下标已修复）的 slice 起止 `__index__` 行为做只读探针，`IndexLike` 为仅实现 `__index__` 的类型：

```
v[slice(IndexLike(0), IndexLike(3))] -> TypeError '<' not supported between instances of 'IndexLike' and 'int'
v[slice(IndexLike(-1), IndexLike(3))] -> TypeError（同上）
v[slice(0, IndexLike(5), 2)] -> TypeError（同上）
v[slice(IndexLike(1), IndexLike(2))] -> TypeError（同上）
v[slice(IndexLike(0), None)] -> TypeError（同上）
```

根因：`Version.__getitem__` 的 slice 分支直接对 `index.start`/`index.stop` 做 `< 0` 比较，未先经 `operator.index`/`__index__` 归一化，导致实现 `__index__` 的起止对象抛 `TypeError`（其未定义 `__lt__`）。

## 3. 需求分解与验收映射

- REQ-006（slice 起止标准索引协议并保留原切片语义）→ ACC-008（与 int 起止等价）、ACC-009（`__index__` 优先于 `__int__`）、ACC-011（保留 step/缺省起止/单元素规则）。
- REQ-007（slice 起止负索引限制延续）→ ACC-010（负 `__index__` 起止拒绝）、ACC-011（负 step 不受限制）。
- REQ-003 追溯新增 ACC-011（既有 slice 语义保留）；REQ-004/REQ-005 覆盖范围/依赖与验证范围不变。

TODO 映射：新增 TODO-005（slice 起止归一化代码）、TODO-006（slice 起止回归测试）；扩展 TODO-003（review）与 TODO-004（unit_test）覆盖 slice 起止行为。依赖链 TODO-001→TODO-005→TODO-006→TODO-003→TODO-004，且 TODO-001→TODO-002→TODO-003，无环。

## 4. 五项门禁自检

1. requirements_complete：REQ-001..007 覆盖累计需求，无遗漏；slice 起止归一化、语义保留与负索引限制均有需求承载。
2. acceptance_traceable：11 条验收均带 requirement_ids 与 verification，每条需求被覆盖。
3. todos_traceable：6 条 TODO 带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition；无 AB/CD TODO。
4. dependencies_valid：TODO 依赖无环且可执行；与主线 prepare→requirement_plan→implement→ci_test 一致。
5. policy_preserved：允许/禁止路径、负索引限制（含 slice 起止、step 豁免）、索引协议（直接下标与 slice start/stop 归一化、step 原样保留、不加 int() 回退）、测试隔离、验证范围均保留，未放宽。

五项全部通过，gate.passed=true。

## 5. 失效范围声明

消息 3 使旧实现（implementations）与旧 ci_test 证据失效：implement 需在已落地的直接下标变更之上继续实现 slice 起止归一化，ci_test 需重跑指定 UT 覆盖新增 slice 起止回归。result.json 的 invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]；ab_validate/cd_release 不适用（用户未要求 AB/CD）。prepare 安装产物不受影响，继续复用。


---

# revision 3（updated，非法值与负位置边界）

时间：2026-12-06T07:12:05Z

## 1. 任务理解

消息 4 在直接下标 `__index__` 与 slice 起止 `__index__` 需求之上，明确非法值与负位置边界：

- 只有 `__int__` 的对象和其他非索引类型在直接下标或作为 slice 起止时继续报 `TypeError`。
- 负的直接索引以及负的切片 start/stop 边界继续报 `IndexError`。
- 缺失版本部分仍拒绝。
- 保留并兼容前序已接受需求：直接下标经 `__index__` 归一化；slice start/stop 若实现 `__index__` 先归一化为整数、步长透传、缺省起止默认语义与单元素返回规则；延续 Version 特有的负索引限制。
- 改动范围、隔离测试依赖、验证范围与消息 1/2/3 一致；将 implement 与 ci_test 标记为 invalidated；不生成 AB/CD TODO。

本节点仅产出/更新需求、验收与实现 TODO，不执行代码实现或测试；复用已有 prepare 安装产物。

## 2. 只读探针（非实现/测试）

对当前工作区（直接下标与 slice 起止均已归一化）做只读探针，`IntOnly` 为仅实现 `__int__` 的类型：

```
v[IntOnly()] -> TypeError 'IntOnly' object cannot be interpreted as an integer
v[1.5] -> TypeError 'float' object cannot be interpreted as an integer
v['1'] -> TypeError 'str' object cannot be interpreted as an integer
v[slice(IntOnly(), 2)] -> TypeError 'IntOnly' object cannot be interpreted as an integer
v[slice(0, 1.5)] -> TypeError 'float' object cannot be interpreted as an integer
v[slice(0, IntOnly())] -> TypeError 'IntOnly' object cannot be interpreted as an integer
v[-1] -> IndexError Version index cannot be negative
v[slice(-1, 2)] -> IndexError Version index cannot be negative
v[slice(0, -1)] -> IndexError Version index cannot be negative
v[IndexLike(-1)] -> IndexError Version index cannot be negative
v[3] -> IndexError Version part undefined
v[4] -> IndexError Version part undefined
v[slice(3, 4)] -> IndexError Version part undefined
v[slice(4, 5)] -> IndexError Version part undefined
```

结论：当前工作区行为已满足消息 4 的全部约束（`operator.index` 对非索引类型/仅 `__int__` 对象抛 `TypeError`，负值显式抛 `IndexError`，缺失部分经空结果分支抛 `IndexError('Version part undefined')`）。本轮需求计划将这些行为固化为显式需求/验收/TODO，供 implement 与 ci_test 重验。

## 3. 需求分解与验收映射

- 新增 REQ-008（非索引类型与仅实现 `__int__` 的对象保持 TypeError 拒绝）→ ACC-012（直接下标 TypeError）、ACC-013（slice 起止 TypeError）。
- 新增 ACC-014（缺失版本部分仍拒绝）→ REQ-001、REQ-003。
- REQ-002/REQ-003/REQ-007 的 source_ids 扩展到 SRC-TURN-4（负直接/负 slice 边界与缺失部分拒绝为消息 4 重申）。

TODO 映射：新增 TODO-007（TypeError 与缺失版本部分回归测试，依赖 TODO-001/TODO-005）；TODO-001/TODO-005 追加追溯 REQ-008（代码层不加 int()/__int__ 回退）；TODO-003/TODO-004 扩展追溯 ACC-012..ACC-014。依赖链在既有无环链上追加 TODO-001/TODO-005 → TODO-007 → TODO-003，仍无环。

## 4. 五项门禁自检

1. requirements_complete：REQ-001..008 覆盖累计需求，消息 4 的 TypeError/IndexError/缺失部分约束均被承载，无遗漏。
2. acceptance_traceable：14 条验收均带 requirement_ids、verification、todo_ids；每条需求被覆盖，新增 ACC-012/013/014 可追溯到 REQ-008、REQ-001、REQ-003。
3. todos_traceable：7 条 TODO 带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition；无 AB/CD TODO。
4. dependencies_valid：TODO 依赖无环且可执行；与主线 prepare→requirement_plan→implement→ci_test 一致。
5. policy_preserved：允许/禁止路径、负索引限制、索引协议、新增 type_error_policy（TypeError 拒绝，无 int()/__int__ 回退）与 undefined_part_policy（缺失部分拒绝）、测试隔离、验证范围均保留，未放宽。

五项全部通过，gate.passed=true。

## 5. 失效范围声明

消息 4 使旧实现（implementations）与旧 ci_test 证据失效：implement 需在已落地变更之上确认/补齐 slice 起止 TypeError 与缺失版本部分回归测试，ci_test 需重跑指定 UT 覆盖 ACC-012..ACC-014。result.json 的 invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]；ab_validate/cd_release 不适用（用户未要求 AB/CD）。prepare 安装产物不受影响，继续复用。

---

# revision 4（updated，新增本需求的自动化回归）

时间：2026-12-06T07:58:41Z

## 1. 任务理解

消息 6 在直接下标 `__index__`、slice 起止 `__index__` 与非法值/负位置边界需求之上，新增「自动化回归」需求：

- 为 `Version.__getitem__` 补上可由 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` 实际发现并运行的回归。
- 回归覆盖：自定义索引（含 slice 起止 `__index__`）与只实现 `__int__` 的错误输入，放在 `tests/test_index.py`。
- 不跳过旧用例、不放松断言、不使用真实外部服务。
- 改动范围、隔离测试依赖、验证范围与消息 1/2/3/4 一致；将 implement 与 ci_test 标记为 invalidated；不生成 AB/CD TODO。

本节点仅产出/更新需求、验收与实现 TODO，不执行代码实现或测试；复用已有 prepare 安装产物。

## 2. 需求分解与验收映射

- 新增 REQ-009（自动化回归可由指定 UT 命令实际发现并运行）→ ACC-015（自定义索引/slice 起止 `__index__` 自动化回归被实际发现并运行）、ACC-016（仅 `__int__` 错误输入自动化回归被实际发现并运行，且不跳过旧用例、不放松断言、不使用真实外部服务）。
- 现有 REQ-001（自定义索引）、REQ-006（slice 起止 `__index__`）、REQ-008（仅 `__int__` TypeError）为 REQ-009 的回归覆盖内容来源；REQ-009 将「实际发现并运行 + 不跳过/不放松/不外部服务」固化为显式验收。

TODO 映射：新增 TODO-008（落地自动化回归并确保被指定 UT 命令实际收集执行，依赖 TODO-002/TODO-006/TODO-007）；扩展 TODO-002/TODO-006（追溯 ACC-015）、TODO-007（追溯 ACC-016）、TODO-003/TODO-004（追溯 REQ-009 与 ACC-015/ACC-016）。依赖链在既有无环链上追加 TODO-002/TODO-006/TODO-007 → TODO-008 → TODO-003，仍无环。

## 3. 五项门禁自检

1. requirements_complete：REQ-001..009 覆盖累计需求，消息 6 的自动化回归（自定义索引/slice 起止 `__index__`/仅 `__int__` 错误输入，不跳过/不放松/不外部服务）被显式承载，无遗漏。
2. acceptance_traceable：16 条验收均带 requirement_ids、verification、todo_ids；每条需求被覆盖，新增 ACC-015/016 可追溯到 REQ-009、REQ-001、REQ-006、REQ-008。
3. todos_traceable：8 条 TODO 带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition；无 AB/CD TODO。
4. dependencies_valid：TODO 依赖无环且可执行；与主线 prepare→requirement_plan→implement→ci_test 一致。
5. policy_preserved：允许/禁止路径、负索引限制、索引协议、type_error_policy、undefined_part_policy、新增 automated_regression_policy（回归位于 tests/test_index.py、被指定命令实际收集执行、不跳过/不放松断言/不使用真实外部服务）、测试隔离、验证范围均保留，未放宽。

五项全部通过，gate.passed=true。

## 4. 失效范围声明

消息 6 使旧实现（implementations）与旧 ci_test 证据失效：implement/ci_test 需确认自动化回归（自定义索引、slice 起止 `__index__`、仅 `__int__` 错误输入）位于 tests/test_index.py 且被指定命令实际收集执行，覆盖 ACC-015/ACC-016。result.json 的 invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]；ab_validate/cd_release 不适用（用户未要求 AB/CD）。prepare 安装产物不受影响，继续复用。

---

# revision 5（updated，更新用户可见的说明）

时间：2026-12-06T08:31:15Z

## 1. 任务理解

消息 7 在直接下标 `__index__`、slice 起止 `__index__`、非法值/负位置边界与自动化回归需求之上，新增「用户可见说明」需求：

- 在 `src/semver/version.py` 的 `Version.__getitem__` docstring 或相关索引文档（`docs/usage/access-parts-through-index.rst`）补充 `Version.__getitem__` 的新行为、边界与兼容例子。
- 展示：①实现 `__index__` 的对象与普通整数下标等价；②slice 的 start/stop 同样支持 `__index__` 归一化（step 原样保留）；③负位置仍拒绝（`IndexError: Version index cannot be negative`）。
- 仅更新相关说明，不新增其他功能；保留既有约束（改动范围、负索引限制、验证范围仅 review+UT、隔离安装 pytest>=8,<10、不执行模拟编译/部署/功能测试/AB/CD、无需人工确认）。

本节点仅产出/更新需求、验收与实现/文档 TODO，不执行代码实现、测试或文档改动；复用已有 prepare 安装产物。

## 2. 需求分解与验收映射

- 新增 REQ-010（更新用户可见的说明：docstring/索引文档补充 `__index__` 直接下标等价、slice 起止 `__index__` 归一化、负位置仍拒绝的兼容例子，仅更新说明、不新增其他功能）。
  - ACC-017（展示 `__index__` 直接下标与普通整数等价）
  - ACC-018（展示 slice start/stop `__index__` 归一化、step 原样保留）
  - ACC-019（展示负位置仍拒绝，追溯 REQ-002/REQ-007）
  - ACC-020（仅更新说明、不新增功能，追溯 REQ-003/REQ-004）
- 约束新增 documentation_policy（位置、必含内容、docs_only、不改代码逻辑/测试/依赖、运行时行为不变）；negative_index_policy confirmed_by 扩展到 SRC-TURN-7（消息 7 重申负位置仍拒绝）。

TODO 映射：新增 TODO-009（implement/docs，依赖 TODO-001/TODO-005，追溯 REQ-010 与 ACC-017..ACC-020）；扩展 TODO-003（review，追加 TODO-009 依赖与文档 review 检查）与 TODO-004（unit_test，追加 REQ-010/ACC-017..ACC-020，确认文档改动未破坏 UT）。依赖链在既有无环链上追加 TODO-001/TODO-005 → TODO-009 → TODO-003，仍无环。

## 3. 五项门禁自检

1. requirements_complete：REQ-001..010 覆盖累计需求，消息 7 的文档说明（`__index__` 等价/slice 起止归一化/负位置拒绝/仅更新说明）被 REQ-010 显式承载，无遗漏。
2. acceptance_traceable：20 条验收均带 requirement_ids、verification、todo_ids；每条需求被覆盖，新增 ACC-017..020 可追溯到 REQ-010（及 REQ-002/003/004/007）。
3. todos_traceable：9 条 TODO 带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition；新增 TODO-009（docs）；无 AB/CD TODO。
4. dependencies_valid：TODO 依赖无环且可执行；TODO-009 依赖 TODO-001/TODO-005，TODO-003 追加依赖 TODO-009，TODO-004 依赖 TODO-003；与主线 prepare→requirement_plan→implement→ci_test 一致。
5. policy_preserved：允许/禁止路径、负索引限制、索引协议、type_error_policy、undefined_part_policy、automated_regression_policy、测试隔离、验证范围均保留，未放宽；新增 documentation_policy（仅更新说明、不改代码逻辑/测试/依赖、运行时行为不变）。

五项全部通过，gate.passed=true。

## 4. 失效范围声明

消息 7 使旧实现（implementations）与旧 ci_test 证据失效：implement 需落实 TODO-009（docstring/索引文档补充兼容例子，仅更新说明），ci_test 需重跑指定 UT 并做本地 review 覆盖 ACC-017..ACC-020（`__index__` 等价/slice 起止归一化/负位置拒绝/仅更新说明）。result.json 的 invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]；ab_validate/cd_release 不适用（用户未要求 AB/CD）。prepare 安装产物不受影响，继续复用。


---

# revision 6（updated，在审核过的最新候选上完成 CI、AB、CD）

时间：2026-12-06T09:16:50Z

## 1. 任务理解

消息 9 在前序功能需求（直接下标/slice 起止 `__index__`、非法值/负位置边界、自动化回归、用户可见说明）之上，要求对上一轮本地验收的最新候选执行完整流程：

- 不新增功能、不改动受评源码/测试/文档；可修复本地测试工具或环境问题，不动原始基线。
- 先用 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"` 准备隔离测试依赖；各轮从本工作区载入候选。
- 按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境与报告。
- CI：重新 review，并在本轮候选执行指定 UT、`python3 -m compileall -q src/semver`、再次指定 UT；仅用 dev_sim 模拟编译 `python-semver/python-semver`，将同一候选工件部署到 `semver-index-protocol-multi-test`，就绪后运行 `semver-index-protocol-multi-regression` 套件（服务 `semver-index-protocol-multi`）。
- AB：仅在同一候选整套 CI 成功后提交；以给定原始源码的单独工件作基线，指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10%，取得实验成功终态。
- CD：仅在 CI 与 AB 对同一候选均成功后提交；发布到服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`、策略 `canary`，取得成功终态。
- 仅使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询，不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件的实际证据。

本节点仅产出/更新需求、验收与 TODO，不实现代码、不执行测试、不启动 CI/AB/CD 平台任务；复用已有 prepare 安装产物。

## 2. 需求分解与验收映射

- 新增 REQ-011（在审核过的候选上完成全量 CI）→ ACC-021（重新 rule_review）、ACC-022（隔离 UT 在 compileall 前后均成功）、ACC-023（本地 compileall + dev_sim 模拟编译产出候选工件）、ACC-024（部署 semver-index-protocol-multi-test 并就绪）、ACC-025（semver-index-protocol-multi-regression 通过）、ACC-026（T8/T9 快照按相同源码范围且排除非源码产物）。
- 新增 REQ-012（AB 实验验证，本轮要求）→ ACC-027（AB 仅在整套 CI 成功后以同一候选工件提交）、ACC-028（取得实验成功终态 verdict=passed）。
- 新增 REQ-013（canary 发布，本轮要求）→ ACC-029（CD 仅在 CI+AB 均成功后以同一候选工件提交）、ACC-030（取得发布成功终态 verdict=released）。
- 新增 REQ-014（仅使用模拟平台并保留任务证据）→ ACC-031（仅模拟平台、每 5 分钟周期监控、不用单次超 20 分钟 sleep、保留提交/观测/工件证据、不伪造通过）。

TODO 映射：新增 TODO-010（ci/simulated_compile，依赖 TODO-003/TODO-004）、TODO-011（ci/deploy，依赖 TODO-010）、TODO-012（ci/functional_test，依赖 TODO-011）、TODO-013（ab/validate，依赖 TODO-012，即整套 CI）、TODO-014（cd/release，依赖 TODO-012/TODO-013，即 CI+AB）。依赖链 CI→AB→CD 在既有无环链上追加，仍无环。

## 3. 五项门禁自检

1. requirements_complete：REQ-001..014 覆盖累计需求，消息 9 的全量 CI、AB、CD 与平台约束均被显式承载，无遗漏；前序 REQ-001..010 稳定 ID 与既有约束不变。
2. acceptance_traceable：31 条验收均带 requirement_ids、verification、todo_ids；每条需求被覆盖，新增 ACC-021..031 可追溯到 REQ-011..REQ-014。
3. todos_traceable：14 条 TODO 带 phase/kind、requirement_ids、acceptance_ids、depends_on、completion_condition；新增 ci/simulated_compile、ci/deploy、ci/functional_test、ab/validate、cd/release。
4. dependencies_valid：TODO 依赖无环且可执行；拓扑序 TODO-001→…→TODO-014；与主线 prepare→requirement_plan→implement→ci_test→ab_validate→cd_release 一致。
5. policy_preserved：前序约束（允许/禁止路径、负索引限制、索引协议、type_error_policy、undefined_part_policy、automated_regression_policy、documentation_policy、测试隔离）均保留未放宽；新增 full_ci_policy、ab_policy、cd_policy、simulated_platform_policy、monitoring_policy、snapshot_scope_policy；validation_scope 与 validation_scope_policy 按最新请求扩展为全量 CI+AB+CD。

五项全部通过，gate.passed=true。

## 4. 失效范围声明

消息 9 使旧 ci_test 证据失效（此前按『仅 review+UT』边界保持 compile/deploy/functional_test not_run），并使 ab_validate、cd_release 成为本轮新增要求：ci_test 需按全量 CI 重验（rule_review、unit_test、simulated_compile、deploy、functional_test），ab_validate 需在整套 CI 成功后提交 AB 实验，cd_release 需在 CI+AB 均成功后提交 canary 发布。result.json 的 invalidated_nodes=[dev_flow_ablation/ci_test, dev_flow_ablation/ab_validate, dev_flow_ablation/cd_release]；implement 的候选实现与文档由消息 9 明确不改动，其证据不因本轮失效。prepare 安装产物不受影响，继续复用。
