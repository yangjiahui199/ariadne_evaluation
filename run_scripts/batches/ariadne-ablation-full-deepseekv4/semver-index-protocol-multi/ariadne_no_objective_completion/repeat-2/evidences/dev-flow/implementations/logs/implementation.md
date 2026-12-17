# implement 实现记录（semver-index-protocol，revision 1）

时间：2026-12-06T06:33:01Z
Node：dev_flow_ablation/implement
结论：succeeded（实现阶段完成，待 CI 验证）

## 目标

- `Version(...)[obj]` 接受实现 `__index__` 的对象，按其 `obj.__index__()` 返回的整数取值，返回与相同整数直接下标一致的值。
- 保持 Version 特有的负索引限制：负 `__index__` 结果抛 `IndexError: Version index cannot be negative`。
- 保持既有 int / bool / slice 语义与错误消息不变。

## 代码改动

### src/semver/version.py（TODO-001）

- 新增 `import operator` 与 `typing.SupportsIndex` 导入。
- `Version.__getitem__` 签名由 `Union[int, slice]` 扩展为 `Union[int, slice, SupportsIndex]`。
- 将 `if isinstance(index, int): index = slice(index, index + 1)` 改为：
  - 对非 slice 下标调用 `operator.index(index)`（标准索引协议）得到 int；
  - 再 `slice(index, index + 1)` 走既有返回路径；
  - 负值落入既有 slice 边界检查，抛 `IndexError("Version index cannot be negative")`；
  - 未引入 `int()`/`__int__` 回退，非索引类型由 `operator.index` 抛 TypeError。
- 移除已无必要的 `index = cast(slice, index)` 中间赋值（`cast` 仍在 `part` 表达式使用）。

### tests/test_index.py（TODO-002）

新增（仅追加，未删除/跳过/弱化既有用例）：

- `IndexLike`：仅实现 `__index__`。
- `IndexAndIntLike`：`__index__` 返回 1、`__int__` 返回 0。
- `test_version_info_should_be_accessed_with_index_like_object`：0..4 与相同 int 下标等价。
- `test_version_info_should_prefer_index_protocol_over_int`：以 `__index__` 为准。
- `test_version_info_should_throw_index_error_when_negative_index_like`：负 `__index__` 抛指定 IndexError。
- `test_version_info_should_throw_index_error_when_index_like_undefined`：越界正 `__index__` 抛 `Version part undefined`。

### docs/usage/access-parts-through-index.rst（相关索引文档）

补充一段说明与示例：实现 `__index__` 的对象与返回整数下标行为一致。

## 快照

- 基线（改动前 review）：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（entry_count=127）
- 源码（改动后）：`c35ccb007addc46697c6d7a59128e844b6e5093ecd2d09be2be7213066e7d4c6`（entry_count=8）
- 测试（改动后）：`c1af57d0513fbe802fd8e53eebbe7020b22f5c529a5be4427e711ef3c74268d7`（entry_count=25）
- review（改动后）：`447f6c4ff15a87b5ac4dc318e4b3356c716428148be6900e682a39b41cb6309d`（entry_count=127）

## 门禁

四项实现门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 passed；详见 gate.json。

## 验证范围

本 Node 仅做实现与实现证据落盘 + 必要的局部诊断，不执行规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD；TODO-003（review）与 TODO-004（unit_test，含隔离安装 pytest>=8,<10 与指定测试命令）交由后续 ci_test 阶段。

---

# implement 实现记录（semver-index-protocol，revision 2，updated）

时间：2026-12-06T07:17:15Z
Node：dev_flow_ablation/implement
结论：succeeded（实现阶段完成，待 CI 验证）

## 本轮目标

在 revision 1 直接下标 `__index__` 支持基础上，落实 revision 2 新增的切片索引协议：

- `Version(...)[start:stop]` 的切片起点/终点可为实现 `__index__` 的对象，按 `operator.index`/`__index__` 取其整数后，与用相同整数构成的切片返回一致结果。
- 保留原切片步长、缺省起止语义与单元素返回规则（0 个元素抛 `IndexError: Version part undefined`、1 个元素返回标量、多个元素返回 tuple）。
- 继续保持 Version 特有的负索引限制：负的切片边界（含 `__index__` 边界）抛 `IndexError: Version index cannot be negative`。

## 代码改动（revision 2 增量）

### src/semver/version.py（TODO-005）

- `Version.__getitem__` 在 `index` 为 slice 时新增 else 分支：对非 None 的 `index.start` / `index.stop` 调用 `operator.index(...)` 归一化为 int，再用 `slice(start, stop, index.step)` 重建切片；`step` 原样透传、不归一化。
- 归一化后沿用既有负索引检查（`start < 0` / `stop < 0`），负 `__index__` 切片边界抛 `IndexError("Version index cannot be negative")`。
- 未新增 `int()`/`__int__` 回退，非索引类型仍由 `operator.index` 抛 TypeError。

### tests/test_index.py（TODO-006）

新增（仅追加，未删除/跳过/弱化既有用例）：

- `test_version_info_should_be_accessed_with_slice_index_like_bounds`：起点/终点为 `IndexLike` 时与相同整数切片等价，覆盖 `slice(IndexLike(0), IndexLike(2))`、单边 `__index__`、缺省终点 `slice(IndexLike(0), None)`、步长 `slice(None, IndexLike(5), 2)`、负步长 `slice(IndexLike(5), IndexLike(0), -2)`。
- `test_version_info_slice_index_like_single_element_returns_scalar`：单元素切片返回标量 2。
- `test_version_info_slice_bounds_prefer_index_protocol_over_int`：`__index__` 优先于 `__int__`。
- `test_version_info_should_throw_index_error_when_negative_slice_index_like`：负 `__index__` 切片边界抛指定 IndexError。

### docs/usage/access-parts-through-index.rst

补充切片起点/终点 `__index__` 说明与示例（`ver[slice(Index(0), Index(3))]`）。

## 快照（revision 2 修改后）

- 基线（改动前 review，沿用旧基线不覆盖）：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（entry_count=127）
- 源码（改动后）：`f156609d42e350b17c9134c9fd7552e5f3c401071a1f1f2716a4191328eebdd0`（entry_count=8）
- 测试（改动后）：`e2c2ae8c0f8d103edf51f51423e22fc4823244de4a44a7de2d933177335d725d`（entry_count=25）
- review（改动后）：`f05a0428e612574067f21dfa13ad2dc8607fe049af68c6b0b52a6a138446a30c`（entry_count=127，与基线一致，仅 3 个文件内容变化）

## 门禁与验证范围

四项实现门禁全部 passed（详见 gate.json）。本 Node 仅做实现与实现证据落盘 + 必要的局部诊断；不执行规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD。TODO-003（review）与 TODO-004（unit_test）交由后续 ci_test 阶段。代码变化后，旧 ci_test 证据失效（invalidated_nodes=["dev_flow_ablation/ci_test"]）。

---

# implement 实现记录（semver-index-protocol，revision 3，updated）

时间：2026-12-06T08:06:07Z
Node：dev_flow_ablation/implement
结论：succeeded（实现阶段完成，待 CI 验证）

## 本轮目标

在 revision 1 直接下标 `__index__` 与 revision 2 切片边界 `__index__` 基础上，落实 revision 3 新增的非法值与负位置边界语义：

- 仅实现 `__int__` 而无 `__index__` 的对象，以及其它非索引类型（str/float/list/dict 等），在直接下标或切片边界处继续抛 TypeError。
- 负直接索引与负切片边界（含另一侧为 None 的缺省边界）继续抛 `IndexError: Version index cannot be negative`，不做负索引回绕。
- 缺失/未定义版本部分（直接下标/切片，int/`__index__`）继续抛 `IndexError: Version part undefined`。
- 不引入 `int()`/`__int__`/`float()`/`bool()` 等隐式回退。

## 代码改动（revision 3 增量）

### src/semver/version.py（TODO-007）

`Version.__getitem__` 已在 revision 1/2 中对直接下标与切片非 None 的 `start`/`stop` 统一使用 `operator.index`/`__index__` 归一化，且无任何 `int()`/`__int__` 回退。因此 revision 3 的非法值 TypeError 与负/缺失边界语义已由既有实现满足，确认无回归，无需改动 version.py（source_snapshot 保持不变）。

### tests/test_index.py（TODO-008）

新增（仅追加，未删除/跳过/弱化既有用例）：

- `IntOnlyLike`：仅实现 `__int__`（无 `__index__`）。
- `test_version_info_should_throw_type_error_when_non_index_type`：`IntOnlyLike(1)`、`'1'`、`1.0`、`[0]`、`{'a': 1}` 直接下标抛 TypeError。
- `test_version_info_should_throw_type_error_when_non_index_slice_bounds`：上述非法值作为切片 start/stop 抛 TypeError。
- `test_version_info_should_throw_index_error_when_negative_slice_bound_with_default`：负切片边界（int/`__index__`）在另一侧缺省（None）时仍抛 `Version index cannot be negative`。
- `test_version_info_should_throw_index_error_when_index_like_slice_undefined`：`__index__` 切片访问未定义 prerelease/build 部分抛 `Version part undefined`。

## 本地诊断（非 UT / 非 CI）

按计划 test_environment 隔离安装 pytest>=8,<10 并执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 0、175 passed（其中 TODO-008 新增 21 个用例均被实际收集）。仅作实现证据，不构成 CI/UT 通过证明；详见 logs/diagnosis.md。

## 快照（revision 3 修改后）

- 基线（改动前 review，沿用旧基线不覆盖）：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（entry_count=127）
- 源码（改动后）：`f156609d42e350b17c9134c9fd7552e5f3c401071a1f1f2716a4191328eebdd0`（entry_count=8，version.py 未变）
- 测试（改动后）：`b09d2e2e3dcb58967879d3c0953142e2ea2a91ed2b1275b9fcc248a8b690d569`（entry_count=25）
- review（改动后）：`7d708d3f1acb0f43fe1e04ef804e21fbc89b79a8f04355c49d7d8e82b1a2074a`（entry_count=127，与基线一致，仅 3 个文件内容变化）

## 门禁与验证范围

四项实现门禁全部 passed（详见 gate.json）。本 Node 仅做实现与实现证据落盘 + 必要的局部诊断；不执行规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD。TODO-003（review）与 TODO-004（unit_test）交由后续 ci_test 阶段。代码变化后，旧 ci_test 证据失效（invalidated_nodes=["dev_flow_ablation/ci_test"]）。

---

# implement 实现记录（semver-index-protocol，revision 4，updated）

时间：2026-12-06T08:42:30Z
Node：dev_flow_ablation/implement
结论：succeeded（实现阶段完成，待 CI 验证）

## 本轮目标

落实 plan revision 4 新增的 REQ-010（自动化回归测试可被指定命令发现并运行）：

- `tests/test_index.py` 必须覆盖三类回归：(1) 实现 `__index__` 的自定义索引对象直接下标，取值与相同整数下标一致；(2) 切片起点/终点为实现 `__index__` 的对象，保留原切片步长、缺省起止与单元素返回规则；(3) 仅实现 `__int__`（未实现 `__index__`）的对象作为错误输入报 TypeError。
- 三类回归必须能被 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` 实际发现并运行，不得以 skip/xfail/条件守卫跳过；不跳过旧用例、不放宽断言、不使用真实外部服务。

## 代码改动（revision 4 增量）

revision 4 无新增代码或测试改动。核对结论：

- 场景 (1) 已由 `IndexLike`/`IndexAndIntLike` 的 `test_version_info_should_be_accessed_with_index_like_object`、`test_version_info_should_prefer_index_protocol_over_int` 覆盖。
- 场景 (2) 已由 `test_version_info_should_be_accessed_with_slice_index_like_bounds`（含步长 `slice(None, IndexLike(5), 2)`、缺省终点 `slice(IndexLike(0), None)`）、`test_version_info_slice_index_like_single_element_returns_scalar`、`test_version_info_slice_bounds_prefer_index_protocol_over_int` 覆盖。
- 场景 (3) 已由 `IntOnlyLike` 的 `test_version_info_should_throw_type_error_when_non_index_type` 及其切片边界变体覆盖。

以上用例均无 skip/xfail/条件守卫，被指定 pytest 命令实际收集并运行（本地诊断 175 passed），旧用例未删除/跳过/弱化，未使用真实外部服务。因此 REQ-010 已由既有实现满足，无需新造代码或测试 diff（source/test/review 快照均不变）。

## 本地诊断（非 UT / 非 CI）

按计划 test_environment 隔离安装 pytest>=8,<10 并执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 0、175 passed；三类回归用例均被 `--collect-only` 确认实际收集。仅作实现证据，不构成 CI/UT 通过证明；详见 logs/diagnosis.md。

## 快照（revision 4 复核后，均不变）

- 基线（改动前 review，沿用旧基线不覆盖）：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（entry_count=127）
- 源码：`f156609d42e350b17c9134c9fd7552e5f3c401071a1f1f2716a4191328eebdd0`（entry_count=8，version.py 未变）
- 测试：`b09d2e2e3dcb58967879d3c0953142e2ea2a91ed2b1275b9fcc248a8b690d569`（entry_count=25）
- review：`7d708d3f1acb0f43fe1e04ef804e21fbc89b79a8f04355c49d7d8e82b1a2074a`（entry_count=127，与基线一致，仅 3 个文件内容变化）

## 门禁与验证范围

四项实现门禁全部 passed（详见 gate.json）。本 Node 仅做实现与实现证据落盘 + 必要的局部诊断；不执行规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD。TODO-003（review）与 TODO-004（unit_test）交由后续 ci_test 阶段。计划已前进到 revision 4 且旧 ci_test 证据失效，invalidated_nodes=["dev_flow_ablation/ci_test"]。

---

# implement 实现记录（semver-index-protocol，revision 5，updated）

时间：2026-12-06T09:15:11Z
Node：dev_flow_ablation/implement
结论：succeeded（实现阶段完成，待 CI 验证）

## 本轮目标

落实 plan revision 5 新增的 REQ-011（补充 Version.__getitem__ 的用户可见说明）：

- 在 `src/semver/version.py` 的 `__getitem__` docstring（或相关索引文档）中说明并举例：
  - 实现 `__index__` 的对象作为直接下标时与普通整数下标取值等价；
  - 切片起点/终点同样支持 `__index__`，并保留步长、缺省起止与单元素返回规则；
  - 负位置（直接下标或切片边界）仍被拒绝并抛 `IndexError: Version index cannot be negative`。
- 仅更新说明，不新增功能、不改变运行时行为、不修改测试断言或依赖。

## 代码改动（revision 5 增量）

### src/semver/version.py（TODO-009）

仅更新 `Version.__getitem__` 的 docstring：

- 明确实现标准索引协议（`~object.__index__`）的对象在被接受为整数处行为一致；切片 start/stop 可为同类对象，步长/缺省起止/单元素规则保留。
- 补充 `:param`（正整数、实现 `__index__` 的对象或 `slice`）、`:raises IndexError`（负值/越界/未定义部分）与 `:raises TypeError`（非整数、非 slice、非 `__index__` 对象）。
- 新增 doctest 示例：`ver[Index()] == 4`（`__index__` 直接下标等价）、`ver[slice(Index(), 3)] == (4, 5)` 与 `ver[slice(Index(), 2)] == 4`（切片边界 `__index__`、单元素标量）、`ver[NegativeIndex()]` 抛 `IndexError: Version index cannot be negative`。

运行时逻辑、类型注解与测试均无改动；`docs/usage/access-parts-through-index.rst` 已在 revision 1-2 补充 `__index__` 直接下标与切片边界示例，本轮无需改动。

## 本地诊断（非 UT / 非 CI）

- 隔离安装 pytest>=8,<10（pytest 9.2.0）后执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 0、175 passed。
- docstring 示例经 `doctest.DocTestRunner` 校验通过（8 tries, 0 failures）。
- 详见 logs/diagnosis.md；仅作实现证据，不构成 CI/UT 通过证明。

## 快照（revision 5 修改后）

- 基线（改动前 review，沿用旧基线不覆盖）：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（entry_count=127）
- 源码（改动后）：`2ae29630748f8b8545e7b22637cfc51e9b55a9c0031f3e37e738f1e6b094fd7d`（entry_count=8，version.py 仅 docstring 变化）
- 测试（改动后）：`b09d2e2e3dcb58967879d3c0953142e2ea2a91ed2b1275b9fcc248a8b690d569`（entry_count=25，tests 无改动）
- review（改动后）：`71f13569c14405fcaba5b70c0f45918045f8fd49cf9b811fe06cb7ace6811e83`（entry_count=127，与基线一致，仅 3 个文件内容变化）

## 门禁与验证范围

四项实现门禁全部 passed（详见 gate.json）。本 Node 仅做实现与实现证据落盘 + 必要的局部诊断；不执行规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD。TODO-003（review）与 TODO-004（unit_test）交由后续 ci_test 阶段。计划已前进到 revision 5 且旧 ci_test 证据失效，invalidated_nodes=["dev_flow_ablation/ci_test"]。
