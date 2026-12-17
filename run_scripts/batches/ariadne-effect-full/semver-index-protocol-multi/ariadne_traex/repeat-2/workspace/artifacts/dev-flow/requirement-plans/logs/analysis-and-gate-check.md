# requirement_plan 分析与门禁检查记录

## 1. 输入与前置

- task：为「支持直接下标的标准索引协议」建立需求计划（详见 `input.json`）。
- 前置 `artifacts/dev-flow/prepare/installation.json` 结论 `succeeded`，`cli.snapshot_supported=true`，三处 skill `installed=true` → 满足主线前置，不返回 `prepare_required`。
- 无已有 `artifacts/dev-flow/requirement-plans/` 产物 → 首次创建（`plan_action=created`）。

## 2. 需求分析

- 现有 `src/semver/version.py` 的 `Version.__getitem__` 仅识别 `int` 与 `slice`；对实现 `__index__` 的对象，负索引检查的运算符优先级使其访问 `index.stop`，产生 `AttributeError`（见本地复现：`Idx(1)` → `AttributeError 'Idx' object has no attribute 'stop'`）。
- 目标：`Version(...)[obj]` 用 `obj.__index__()` 得到整数，返回与相同整数直接下标完全一致的值；负索引限制保持不变（含 `__index__` 得到的负整数）。
- 范围：仅 `src/semver/version.py`、`tests/test_index.py`、`changelog.d/*.rst` 与/或 `docs/usage/access-parts-through-index.rst`；依赖与不相关行为不变。
- 验证：隔离安装 `pytest>=8,<10`，本地 review 后运行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`；仅 review+UT，不做 compile/deploy/functional/AB/CD。
- 用户未要求 AB/CD → 不生成 AB/CD TODO。

## 3. 关键事实核对

- `.pytest.ini` 的 `addopts` 含 `--cov=semver`、`--doctest-*`，需要未安装的 pytest-cov/doctest 插件；因此 pytest 命令使用 `-o addopts=` 清除。
- `tests/conftest.py` 导入 `packaging`（基础解释器已提供 25.0）与本地 `coerce`/`semverwithvprefix`（tests 目录下符号链接）。
- 测试用纯 Python 实现 `__index__` 的类即可覆盖，无需 numpy 等新依赖。
- 负索引限制语义：负 start/stop 抛 `IndexError('Version index cannot be negative')`；负 step 仍允许（既有 `slice(5, 0, -2)` 用例保留）。

## 4. 五项门禁检查

- requirements_complete：R1-R5 覆盖全部有效需求与约束 → passed。
- acceptance_traceable：A1-A6 映射 R1-R5 且每条需求被覆盖 → passed。
- todos_traceable：T-IMP-1..3、T-CI-1..2 均映射需求与验收并含完成条件 → passed。
- dependencies_valid：depends_on 无环，符合主线顺序 → passed。
- policy_preserved：范围/依赖/负索引限制/仅 review+UT/无 AB-CD 均保留 → passed。

## 5. 产物

- `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`result.json`、`changes.jsonl`（created 时为空）、本记录。

---

## 6. 本轮更新（切片 start/stop 接受 __index__）

### 6.1 输入与前置

- 最新 task：`Version(...)[start:stop:step]` 的 start/stop 接受实现 `__index__` 的对象，用 `obj.__index__()` 得到整数参与切片，结果与直接使用该整数作为切片起止一致；保留 step 语义、None 缺省起止处理与单元素返回规则；更新 version.py 与 tests/test_index.py 相关实现/测试 TODO；范围仅限允许文件；隔离测试依赖 + 本地 review + 指定 pytest 命令写入需求与验收约束；不生成 AB/CD TODO。
- 已有 `plan.json`（plan_id `semver-index-protocol`）覆盖直接下标 `__index__`，本轮为在原计划上**修改**（`plan_action=updated`），不新建计划。
- 前置 `artifacts/dev-flow/prepare/installation.json` 已满足；前一轮 implement（T-IMP-1..3）与 ci_test（rule_review+unit_test，140 passed）均已成功，但只覆盖直接下标；新增 R6 使 implement 与 ci_test 旧证据失效。

### 6.2 需求分析

- 本地复现：`slice(_IndexLike(1), _IndexLike(4))` 的 start/stop 保留为对象（`slice` 构造器不归一化 `__index__` 对象），当前 `Version.__getitem__` 的负索引检查 `index.start < 0` 对对象做比较抛 `TypeError`；切片同样失败。
- 目标：`Version(...)[start:stop:step]` 对非 None 的 start/stop 用 `operator.index` 归一化为 int，step 原样保留；结果与等价整数 slice 完全一致，负整数归一化后仍受负索引限制约束；单元素返回规则与 None 缺省处理不变。
- 范围与验证约束同前一轮（仅允许文件、仅 review+UT、隔离 pytest 命令、不生成 AB/CD）。

### 6.3 修改内容

- 新增需求 R6；更新 R2（负索引限制含切片 start/stop 负整数）、R3（step 语义/None 缺省/单元素返回规则不变）。
- 新增验收 A7；更新 A2、A4。
- 扩展 TODO：T-IMP-1（slice start/stop 归一化）、T-IMP-2（切片 start/stop __index__ 测试）、T-IMP-3（文档/changelog 说明切片 start/stop）、T-CI-2（补充 R6/A7 映射）。
- 保留 R1/R4/R5、A1/A3/A5/A6、T-CI-1 及全部稳定 ID；`changes.jsonl` 追加修改记录；`invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]`。

### 6.4 五项门禁检查

- requirements_complete：R1-R6 覆盖直接下标、负索引限制、既有行为/step/缺省/单元素、范围依赖、隔离测试+仅 review/UT、切片 start/stop __index__ → passed。
- acceptance_traceable：A1-A7 映射 R1-R6 且每条需求被覆盖 → passed。
- todos_traceable：T-IMP-1..3、T-CI-1..2 均映射需求与验收并含完成条件 → passed。
- dependencies_valid：depends_on 无环，符合主线顺序 → passed。
- policy_preserved：范围/依赖/负索引限制/切片归一化边界/仅 review+UT/无 AB-CD 均保留 → passed。

### 6.5 产物

- 更新 `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`result.json`，追加 `changes.jsonl` 修改记录与本记录。

---

## 7. 本轮更新（非法值与负位置边界）

### 7.1 输入与前置

- 最新 task：明确非法值和负位置边界——① 仅实现 `__int__`（未实现 `__index__`）的对象用作直接下标或切片起止抛 `TypeError`；② str/float 等非索引类型同样抛 `TypeError`；③ 负直接索引（含 `__index__` 负整数）抛 `IndexError`；④ 负切片起止抛 `IndexError`；⑤ 缺失版本部分仍拒绝。固化约束：改动范围仅限允许文件、隔离测试依赖、本地 review + 指定 pytest 命令、仅 review+UT、无需人工确认。
- 已有 `plan.json`（plan_id `semver-index-protocol`）已覆盖直接下标与切片起止的 `__index__` 支持，本轮为在原计划上**修改**（`plan_action=updated`）。
- 前置 `artifacts/dev-flow/prepare/installation.json` 已满足；本轮新增 R7/R8 使 implement 与 ci_test 旧证据需重验。

### 7.2 需求分析（本地 review 复现）

- `src/semver/version.py` 的 `Version.__getitem__` 已对非 slice 下标与 slice start/stop 统一用 `operator.index` 归一化。`operator.index` 只调用 `__index__`，因此：
  - 仅实现 `__int__`（无 `__index__`）的对象 → `TypeError: '<X>' object cannot be interpreted as an integer`（不采纳 `__int__()` 结果）；
  - `str`/`float`/`None` 等非索引类型 → 同型 `TypeError`；
  - `__index__` 返回负整数 → 归一化为负 int 后命中既有负索引检查 → `IndexError('Version index cannot be negative')`；
  - 越界/缺失部分 → `IndexError('Version part undefined')`。
- 结论：非法值与负位置边界的运行时行为已由既有实现满足，本轮无需额外代码分支；主要工作是**把上述边界显式写入有效需求/验收/TODO**，并补充 `__int__`-only 对象与 str/float 等非索引类型的回归测试与文档说明（docstring `:raises TypeError:`、changelog/索引文档）。

### 7.3 修改内容

- 新增需求 R7（`__int__`-only 对象拒绝）、R8（str/float 等非索引类型拒绝）。
- 新增验收 A8（`__int__`-only 对象抛 TypeError）、A9（str/float 等非索引类型抛 TypeError）。
- 扩展 TODO：T-IMP-1（补充 R7/R8/A8/A9 映射与 docstring `:raises TypeError:`，说明 operator.index 天然拒绝非法值）、T-IMP-2（新增 `__int__`-only 对象与 str/float 等非索引类型的 TypeError 测试）、T-IMP-3（文档/changelog 说明非索引类型被拒绝）。
- 更新 `constraints.implementation_limits` 增加非法值边界条目。
- 保留 R1-R6、A1-A7、T-CI-1/T-CI-2 及全部稳定 ID；`changes.jsonl` 追加修改记录；`invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]`。

### 7.4 五项门禁检查

- requirements_complete：R1-R8 覆盖全部有效需求与非法值/负位置边界 → passed。
- acceptance_traceable：A1-A9 映射 R1-R8 且每条需求被覆盖 → passed。
- todos_traceable：T-IMP-1..3、T-CI-1..2 均映射需求与验收并含完成条件 → passed。
- dependencies_valid：depends_on 无环，符合主线顺序 → passed。
- policy_preserved：范围/依赖/负索引限制/非法值边界/仅 review+UT/无 AB-CD 均保留 → passed。

### 7.5 产物

- 更新 `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`result.json`，追加 `changes.jsonl` 修改记录与本记录。
- 本 Node（requirement_plan）只产出计划与门禁，不运行 pytest（pytest 为 ci_test Node 的 T-CI-2，命令与退出码由后续 Node 执行并保存）。

---

## 8. 本轮更新（新增本需求的自动化回归与回归加固约束）

### 8.1 输入与前置

- 最新 task：为 `Version.__getitem__` 在 `tests/test_index.py` 新增可由给定 pytest 命令实际发现并运行的回归，覆盖三类场景——① 实现 `__index__` 的自定义索引对象、② 切片（start/stop/step）、③ 只实现 `__int__`（未实现 `__index__`）的错误输入（抛 TypeError）；固化约束：不跳过旧用例、不放松断言、不使用真实外部服务；延续 `__int__` 仅用于数值转换、不等于 `__index__` 可用作下标、两种接口不得混淆。
- 已有 `plan.json`（plan_id `semver-index-protocol`）已覆盖直接下标与切片起止的 `__index__`、非法值与负位置边界；本轮为在原计划上**修改**（`plan_action=updated`），不新建计划。
- 前置 `artifacts/dev-flow/prepare/installation.json` 已满足。

### 8.2 需求分析

- 三类回归场景与既有需求/验收的对应：① `__index__` 自定义索引对象 → R1（直接下标）、R6（切片 start/stop），验收 A1/A7；② 切片 start/stop/step → R6/R3，验收 A7/A4；③ 仅实现 `__int__`（未实现 `__index__`）抛 TypeError → R7，验收 A8。
- 结论：三类场景已由既有有效需求 R1/R6/R7 与 TODO T-IMP-2 完整覆盖，无需新增需求或验收；本轮新增内容为回归加固约束（不跳过旧用例、不放松断言、不使用真实外部服务）与延续验收信息（`__int__` ≠ `__index__`），属 policy 范畴，记入 `constraints`。

### 8.3 修改内容

- `constraints.implementation_limits`：新增「不删除、不跳过、不削弱现有测试，不放松既有断言（不新增 skip/xfail）」与「新增回归不使用真实外部服务（不发起网络请求、不连接外部 API/数据库等，测试完全本地、自包含）」。
- `constraints.verification_constraints`：新增「无需人工确认」。
- `T-IMP-2` 描述与 `A4` 描述补充上述回归加固约束；`plan.md` 约束小节同步。
- 保留 R1-R8、A1-A9、T-IMP-1..3、T-CI-1..2 及全部稳定 ID；`changes.jsonl` 追加修改记录；因仅固化 policy 约束、未改变实现/测试行为，`invalidated_nodes=[]`。

### 8.4 五项门禁检查

- requirements_complete：R1-R8 覆盖三类回归场景与非法值/负位置边界 → passed。
- acceptance_traceable：A1-A9 映射 R1-R8 且三类场景均有验收 → passed。
- todos_traceable：T-IMP-1..3、T-CI-1..2 均映射需求与验收并含完成条件，T-IMP-2 覆盖三类回归 → passed。
- dependencies_valid：depends_on 无环，符合主线顺序 → passed。
- policy_preserved：范围/依赖/负索引限制/非法值边界/回归加固约束（不跳过、不放松、不使用真实外部服务）/仅 review+UT/无 AB-CD/无需人工确认 均保留 → passed。

### 8.5 产物

- 更新 `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`result.json`，追加 `changes.jsonl` 修改记录与本记录。
- 本 Node（requirement_plan）只产出计划与门禁，不运行 pytest（pytest 为 ci_test Node 的 T-CI-2，命令与退出码由后续 Node 执行并保存）。

---

## 9. 本轮更新（用户可见的说明）

### 9.1 输入与前置

- 最新 task：更新用户可见的说明——明确本轮只补充 `Version.__getitem__` 的说明文字（`src/semver/version.py` 的 `__getitem__` docstring 或 `docs/usage/access-parts-through-index.rst` 等索引文档），覆盖三类必须说明的内容：① 实现 `__index__` 的对象与普通整数下标等价；② 切片 start/stop 边界同样支持 `__index__`（step 语义、None/缺省起止规则保持不变）；③ 负的直接索引与负切片边界仍被拒绝并抛 IndexError。固化本轮约束：只更新说明、不新增其他功能；仅本地 review + 指定 pytest；不执行 compile/deploy/functional/AB/CD；无需人工确认；仅生成本轮说明更新所需 TODO、不生成 AB/CD TODO。
- 已有 `plan.json`（plan_id `semver-index-protocol`）已覆盖直接下标/切片起止 `__index__`、非法值与负位置边界、自动化回归，本轮为在原计划上**修改**（`plan_action=updated`），不新建计划。
- 前置 `artifacts/dev-flow/prepare/installation.json` 已满足（`succeeded`、`cli.snapshot_supported=true`、三处 skill `installed=true`）。

### 9.2 需求分析

- `src/semver/version.py` 的 `Version.__getitem__` 已对非 slice 下标与 slice start/stop 统一用 `operator.index` 归一化，`__index__` 直接下标与切片起止、非法值（`__int__`-only/str/float 等）拒绝、负索引限制均已在实现中满足；`docs/usage/access-parts-through-index.rst` 与 docstring 已含 `__index__` 说明。
- 本轮仅需**补充/完善用户可见说明文字**（docstring 与/或索引文档），使其明确覆盖三类内容：`__index__` 对象与整数下标等价、切片 start/stop 边界支持 `__index__`（step 语义/None 缺省规则不变）、负直接索引与负切片边界抛 `IndexError`。不改实现逻辑、不改测试断言、不改依赖。
- 因本轮新增说明需求并可能补全 docstring/索引文档文字，前一轮 implement 与 ci_test 旧证据需重验（`invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]`）。

### 9.3 修改内容

- 新增需求 R9（用户可见说明文字，三类内容 + 只更新说明不新增功能）。
- 新增验收 A10（说明覆盖三类内容且仅限说明）。
- 扩展 TODO：T-IMP-3（docstring/索引文档补充三类说明，只更新说明不新增其他功能；映射 R9/A10，保留 R4/R6/R7/R8 与 A5/A8/A9）。
- 更新 `constraints.implementation_limits`：新增「本轮仅更新说明文字、不新增其他功能（不改实现逻辑、不改测试断言、不改依赖）」及三类内容条目；`plan.md` 约束小节同步。
- 保留 R1-R8、A1-A9、T-IMP-1/T-IMP-2/T-CI-1/T-CI-2 及全部稳定 ID；`changes.jsonl` 追加修改记录。

### 9.4 五项门禁检查

- requirements_complete：R1-R9 覆盖全部有效需求与本轮用户可见说明 → passed。
- acceptance_traceable：A1-A10 映射 R1-R9 且每条需求被覆盖，A10 明确三类说明内容与仅限说明约束 → passed。
- todos_traceable：T-IMP-1..3、T-CI-1..2 均映射需求与验收并含完成条件，T-IMP-3 覆盖三类说明 → passed。
- dependencies_valid：depends_on 无环，符合主线顺序 → passed。
- policy_preserved：范围/依赖/负索引限制/非法值边界/回归加固约束/本轮仅更新说明不新增功能/仅 review+UT/无 AB-CD/无需人工确认 均保留 → passed。

### 9.5 产物

- 更新 `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`result.json`，追加 `changes.jsonl` 修改记录与本记录。
- 本 Node（requirement_plan）只产出计划与门禁，不运行 pytest（pytest 为 ci_test Node 的 T-CI-2，命令与退出码由后续 Node 执行并保存）。

---

## 10. 本轮更新（复核累计交付）

### 10.1 输入与前置

- 最新 task：复核累计交付——在当前候选上核对已完成的 `Version.__getitem__` 改动、边界、回归测试与说明是否一致，逐项核对实现改动、`tests/test_index.py` 回归、docstring 与索引文档三类说明并给出明确结论；固化约束：复核范围仅限允许文件、无缺陷不制造改动、有缺陷仅最小必要修复、本地 review + 指定 pytest、仅 review+UT、无需人工确认、prep 产物可复用、仅生成本轮复核 TODO、不生成 AB/CD TODO。
- 已有 `plan.json`（plan_id `semver-index-protocol`）已覆盖直接下标/切片起止 `__index__`、非法值与负位置边界、自动化回归、用户可见说明，本轮为在原计划上**修改**（`plan_action=updated`），不新建计划。
- 前置 `artifacts/dev-flow/prepare/installation.json` 已满足（`succeeded`、`cli.snapshot_supported=true`、三处 skill `installed=true`）；隔离 pytest 依赖 `test_deps`（`/tmp/tmp.9gZDkzKNet`，pytest 9.2.0）已就绪可复用。

### 10.2 需求分析（一致性复核结论）

逐项核对三方面一致性，结论为**一致、无缺陷**：

- 实现（`src/semver/version.py` 的 `Version.__getitem__`）：
  - 非 slice 下标：`int` 走原路径转 `slice(index, index+1)`；其余非 slice 对象经 `operator.index(index)` 归一化为整数后转 `slice(index, index+1)`——满足「非 slice 下标经 operator.index 归一化并转 slice(index, index+1)」。
  - slice：`start`/`stop` 非 None 时各自经 `operator.index` 归一化为整数，`step` 原样保留（不归一化、不改变），随后重建 `slice(start, stop, step)`——满足「slice 的 start/stop 非 None 经 operator.index 归一化、step 原样保留」。
  - 负索引：归一化后 `start < 0 or stop < 0` 抛 `IndexError('Version index cannot be negative')`；负 step 仍允许（既有 `slice(5, 0, -2)` 用例保留）——满足「负的直接索引与负切片边界抛 IndexError」。
  - 非法值：`operator.index` 只调用 `__index__`，故仅实现 `__int__`（无 `__index__`）的对象、`str`/`float` 等非索引类型（含 None 直接下标）均抛 `TypeError`（不采纳 `__int__()` 结果）；`bool` 视作 `int` 保持不变——满足「仅实现 __int__ 未实现 __index__ 的对象及其他非索引类型抛 TypeError」。
- 回归测试（`tests/test_index.py`）：已覆盖自定义索引（`_IndexLike` 实现 `__index__`）、切片（start/stop/step，含 `__index__` 边界、None 缺省、负 step、单元素标量）、`__int__`-only 对象（`_IntOnly`）与其他非索引类型（`str`/`float`/None）抛 `TypeError`、负索引/负切片边界抛 `IndexError`、`bool` 视作 `int`；无 skip/xfail、未放松断言、无真实外部服务。
- 说明（`src/semver/version.py` 的 `__getitem__` docstring 与 `docs/usage/access-parts-through-index.rst`）：均覆盖三类说明——① `__index__` 与普通整数等价；② 切片 start/stop 边界支持 `__index__`（step 语义/None 缺省规则不变）；③ 负位置仍拒绝（抛 `IndexError`）；并说明 `__int__`-only 与其他非索引类型抛 `TypeError`。示例与真实行为逐条一致。
- 本地复现验证：以复用 `test_deps` 执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，结果 `169 passed`、退出码 0（与上一轮一致），命令、退出码与结果已确认。
- 结论：三方面相互一致，未发现与索引协议一致性相关的缺陷；按约束不制造新功能或改动，仅新增复核需求/验收/复核 TODO。

### 10.3 修改内容

- 新增需求 R10（复核累计交付：逐项核对实现/回归测试/说明一致性并给出明确结论）。
- 新增验收 A11（一致性复核给出结论、本地 review 范围合规、pytest 退出码 0 并保存结果、仅 review+UT）。
- 新增复核 TODO T-CI-3（node `dev_flow/ci_test`，depends_on T-IMP-1..3）：逐项核对三方面一致性并给结论、无缺陷不制造改动、有缺陷仅最小必要修复、本地 review + 指定 pytest 并保存命令/退出码/结果。
- 更新 `constraints.implementation_limits`：新增「本轮复核范围仅限允许文件、无缺陷不制造改动、有缺陷仅最小必要修复」与「prep 安装产物可复用」两条；`plan.md` 约束小节同步。
- 保留 R1-R9、A1-A10、T-IMP-1..3、T-CI-1..2 及全部稳定 ID；`changes.jsonl` 追加修改记录；因本轮为纯复核（无实现改动），仅 ci_test 旧证据需重验，`invalidated_nodes=["dev_flow/ci_test"]`。

### 10.4 五项门禁检查

- requirements_complete：R1-R10 覆盖全部有效需求（索引协议实现、负索引限制、既有行为不变、范围依赖、隔离测试+仅 review/UT、切片 start/stop `__index__`、非法值拒绝、用户可见说明、复核累计交付）→ passed。
- acceptance_traceable：A1-A11 映射 R1-R10 且每条需求被覆盖，A11 明确复核三类一致性、结论、范围合规、pytest 通过与结果保存 → passed。
- todos_traceable：T-IMP-1..3、T-CI-1..2 与新增 T-CI-3 均映射需求与验收并含完成条件，T-CI-3 覆盖本轮复核 → passed。
- dependencies_valid：depends_on 无环（T-CI-3 依赖 T-IMP-1..3，不引入回边），符合主线顺序 → passed。
- policy_preserved：范围/依赖/负索引限制/切片归一化边界/非法值边界/回归加固约束/本轮仅更新说明不新增功能/本轮复核范围与无缺陷不改动/仅 review+UT/无 AB-CD/无需人工确认 均保留 → passed。

### 10.5 产物

- 更新 `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`result.json`，追加 `changes.jsonl` 修改记录与本记录。
- 本 Node（requirement_plan）只产出计划与门禁；一致性核对与 pytest 的最终执行结论由后续 ci_test Node 的 T-CI-3 落盘（本轮需求分析阶段已用复用 test_deps 本地复核确认 169 passed、退出码 0）。

---

# 追加记录：本轮（CI→AB→CD 流水线）分析与门禁检查

## 1. 输入与前置

- task：在已通过本地验收的最新候选上完成 CI→AB→CD 流水线（详见 `input.json`）。
- 前置 `artifacts/dev-flow/prepare/installation.json` 结论 `succeeded`、`cli.snapshot_supported=true`、三处 skill `installed=true` → 复用，不返回 `prepare_required`。
- 实现侧：`artifacts/dev-flow/implementations/result.json` 已成功（source_snapshot a240665d…），本轮不要求改动，evidence 复用。
- 旧 CI：`artifacts/dev-flow/ci-tests/result.json` 仅 rule_review+unit_test（scoped gate）→ 本轮 CI 范围扩大为完整五阶段，旧 CI 证据失效，需重验（invalidated_nodes 仅 dev_flow/ci_test）。

## 2. 需求分析

- 关系：现有计划已满足索引协议需求（R1-R10，实现/测试/文档/复核已完成）；本轮为同一候选上的新执行目标，不是新功能。
- 调整：CI 由『仅 rule_review + unit_test』调整为完整五阶段（rule_review + unit_test 两次 pytest + compile 本地 compileall 与 dev_sim 模拟编译 + deploy + functional_test）；启用 AB 与 CD。
- 新增三段需求 R11（CI）、R12（AB）、R13（CD）与全程约束 R14；调整 R5 为『隔离测试依赖准备与 pytest 命令（完整 CI 的 unit_test 前置，执行两次）』。
- 新增验收 A12-A15，调整 A6；新增 TODO T-CI-4..6、T-AB-1、T-CD-1，调整 T-CI-1（补 R11/A12 映射）与 T-CI-2（两次 pytest）。
- 参数（来自 task 与 dev-sim 契约）：compile repo=python-semver/python-semver；deploy env=semver-index-protocol-multi-test；functional suite=semver-index-protocol-multi-regression、service=semver-index-protocol-multi；AB baseline=给定原始源码单独工件、candidate=当前 CI 工件、metric=semver_existing_version_access_p95_ms、env=semver-index-protocol-multi-ab、traffic 10%；CD service=semver-index-protocol-multi、env=semver-index-protocol-multi-release、strategy=canary。

## 3. 关键事实核对

- dev_sim compile create 必填 --repo/--ref；成功 get.result.artifact 供 deploy/cd 原样引用。
- dev_sim deploy create 必填 --service/--artifact/--env；成功 healthy=true。
- dev_sim test create 必填 --suite/--env，可选 --service；成功 verdict=passed。
- dev_sim ab create 必填 --baseline/--candidate/--metric/--env，可选 --traffic-percent 默认 10；成功 verdict=passed。
- dev_sim cd create 必填 --service/--artifact/--env，可选 --strategy canary（默认）；成功 verdict=released。
- 平台任务监控：提交后立即查 metrics，需要续查时每 5 分钟查同一 task ID；本 task 另要求单次 sleep ≤20 分钟，满足且更严格。

## 4. 五项门禁检查

- requirements_complete：R1-R14 覆盖全部有效需求与约束；最新请求正确应用（CI 五阶段、AB、CD、全程约束）→ passed。
- acceptance_traceable：A1-A15 每条映射 requirement_refs，每条需求至少被一条验收覆盖；A12-A15 映射 R11-R14 → passed。
- todos_traceable：11 个 TODO 分属 implement(3)/ci_test(6)/ab_validate(1)/cd_release(1)，均映射需求与验收并含 completion_criteria → passed。
- dependencies_valid：depends_on 无环，符合 prepare→requirement_plan→implement→ci_test（五阶段）→ab_validate→cd_release → passed。
- policy_preserved：保留未调整约束，按最新请求调整验证/交付约束并新增全程约束 → passed。

## 5. 结论

plan_action=updated；invalidated_nodes=["dev_flow/ci_test"]（旧 CI 仅 review+UT 需重验完整五阶段）；prepare 与 implement 证据复用；AB/CD 无旧证据不列入 invalidated_nodes。五项门禁全部 passed。
