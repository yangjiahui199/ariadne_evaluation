# 需求与执行计划：Version 索引协议（__index__ 下标与切片起点/终点 __index__）

- plan_id: semver-index-protocol
- 业务根目录: src/semver
- 计划状态: 已更新（updated）——在 REQ-1~REQ-7 基础上新增 REQ-8（本轮仅文档说明更新）

## 1. 背景与问题

`semver.version.Version.__getitem__` 已支持「非 slice 下标经 `operator.index` 转整数」的标准索引协议
（REQ-1），也支持切片 `start`/`stop` 经 `operator.index` 归一化（REQ-5），并保持了整数下标与切片行为
向后兼容（REQ-2）；负位置（负下标/负切片边界）仍被拒绝并抛 `IndexError('Version index cannot be negative')`。

本轮（REQ-8）范围收敛为「仅用户可见说明更新」：在 `src/semver/version.py` 的
`Version.__getitem__` docstring 与/或 `docs/usage/access-parts-through-index.rst` 中补充并明确三点——

1. 实现 `__index__` 的对象与普通整数下标等价（`self[obj]` 与 `self[obj.__index__()]` 结果一致）；
2. 切片 `start`/`stop` 边界同样支持 `__index__`（`None` 保持缺省、`step` 原样透传）；
3. 负位置（负下标与负切片边界）仍被拒绝并抛 `IndexError('Version index cannot be negative')`。

本轮不新增任何功能，不改动 `version.py` 中 docstring 之外的实现逻辑，也不改动
`tests/test_index.py` 与 `changelog.d/`（均属已完成历史轮次）。

## 2. 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | `Version.__getitem__` 支持标准索引协议 `__index__`：用 `operator.index(obj)` 得到整数并取值，结果与直接整数下标一致；非 int/slice 且无 `__index__` 的对象按协议抛 `TypeError`。 |
| REQ-2 | 整数下标与切片行为向后兼容，既有 `tests/test_index.py` 用例不回归。 |
| REQ-3 | 变更范围严格限定在 `src/semver/version.py`、`tests/test_index.py`、`changelog.d/` 与 `docs/usage/access-parts-through-index.rst`。 |
| REQ-4 | 本轮仅执行 review 与单元测试；不执行模拟编译、部署、功能测试、AB 或 CD；不生成 AB/CD TODO；无需人工确认。 |
| REQ-5 | 切片起点/终点支持 `__index__`：`start`/`stop`（非 None）经 `operator.index` 解析为整数索引；step 原样透传、步长语义不变；None 缺省行为与原实现一致；单元素返回规则不变；负整数抛 `IndexError('Version index cannot be negative')`、非 int 抛 `TypeError`。 |
| REQ-6 | 仅实现 `__int__` 而未实现 `__index__` 的对象与其它非索引类型一样，在作为下标或切片 start/stop 时抛 `TypeError`；实现不得用 `int()` 代替 `operator.index()` 静默接受此类对象，负数/缺失部分的既有语义不变。 |
| REQ-7 | 回归测试完整性约束：补充 tests/test_index.py 回归测试时不跳过旧用例、不放松断言、不使用真实外部服务。 |
| REQ-8 | 本轮仅更新用户可见文档：在 `__getitem__` docstring 与/或索引文档补充新行为、边界与兼容性示例，范围仅限文档、不新增功能。 |

## 3. 验收标准

| ID | 映射需求 | 验收标准 |
| --- | --- | --- |
| ACC-1 | REQ-1 | `Version(...)[obj]`（obj 实现 `__index__`）返回值与 `Version(...)[obj.__index__()]` 完全一致，覆盖各有效 part。 |
| ACC-2 | REQ-1 | `__index__()` 返回越界非负整数 → `IndexError('Version part undefined')`。 |
| ACC-3 | REQ-1 | `__index__()` 返回负整数 → `IndexError('Version index cannot be negative')`。 |
| ACC-4 | REQ-1 | `__index__()` 返回非 int（或非 int/slice 且无 `__index__`）→ `TypeError`（由 `operator.index` 抛出）。 |
| ACC-5 | REQ-2 | 既有整数下标与切片用例全部通过，无回退。 |
| ACC-6 | REQ-3 | diff 仅落在允许路径内，无范围外变更项。 |
| ACC-7 | REQ-4 | CI 仅执行 rule_review + unit_test；compile/deploy/functional_test 为 not_run；无 AB/CD TODO。 |
| ACC-8 | REQ-5 | `slice(Index(s), Index(t))` 结果与 `slice(s, t)` 完全一致，覆盖起点与终点两个位置。 |
| ACC-9 | REQ-5 | start/stop 为 `__index__` 对象且 step 非 None 时（正/负步长）结果与等价整数切片一致，步长语义不变。 |
| ACC-10 | REQ-5 | start 或 stop 为 None 的缺省行为与原实现一致，包括一侧缺省、另一侧为 `__index__` 对象。 |
| ACC-11 | REQ-5 | 过滤 None 后长度为 1 时返回标量；空结果抛 `IndexError('Version part undefined')`。 |
| ACC-12 | REQ-5 | start/stop 的 `__index__()` 返回负整数 → `IndexError('Version index cannot be negative')`；返回非 int → `TypeError`。 |
| ACC-13 | REQ-6 | 仅实现 `__int__()` 而未实现 `__index__()` 的对象作为下标 → `TypeError`（非 IndexError 或其它异常），与字符串等非索引类型一致。 |
| ACC-14 | REQ-6 | 仅实现 `__int__()` 而未实现 `__index__()` 的对象作为切片 start 或 stop → `TypeError`；负切片边界/缺失部分既有用例不回归。 |
| ACC-15 | REQ-7 | tests/test_index.py 既有用例全部保持运行且断言未被放宽：无新增 skip/xfail、无删除或改名规避，既有断言（异常类型、消息匹配、返回值）保持不变并继续通过。 |
| ACC-16 | REQ-7 | 测试不依赖真实外部服务：仅本地隔离安装 pytest(>=8,<10) 运行，无网络/真实 API/数据库等外部依赖；本轮仅 rule_review + unit_test。 |
| ACC-17 | REQ-8 | 文档明确说明 `__index__` 对象与普通整数下标等价（`self[obj] == self[obj.__index__()]`），并附可运行的兼容性示例（自定义 `__index__` 类）。 |
| ACC-18 | REQ-8 | 文档明确说明切片 start/stop 边界同样支持 `__index__`（None 缺省、step 透传），并附与等价整数切片一致的示例。 |
| ACC-19 | REQ-8 | 文档明确说明负位置仍被拒绝：负下标/负切片边界抛 `IndexError('Version index cannot be negative')`。 |
| ACC-20 | REQ-8 | 变更范围仅限文档：version.py 仅 `__getitem__` docstring、索引文档仅文本补充；无逻辑/类型注解/行为改动，tests/test_index.py 与 changelog.d/ 无进一步改动，不新增功能。 |
| ACC-21 | REQ-8 | 本地 review 无违规，且 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` 退出码 0。 |

## 4. 实现 TODO

| ID | 类型 | 标题 | 依赖 | 状态 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | 修改 `Version.__getitem__` 支持 `__index__` | — | completed |
| TODO-2 | implement | 为 `__index__` 协议补充单元测试 | TODO-1 | completed |
| TODO-3 | implement | 补充 changelog 片段与索引文档 | TODO-1 | completed |
| TODO-4 | ci_test | 执行 rule_review 与 unit_test 验证 | TODO-2, TODO-3 | completed |
| TODO-5 | implement | 修改 `Version.__getitem__` 支持切片起点/终点 `__index__` | TODO-1 | completed |
| TODO-6 | implement | 为切片起点/终点 `__index__` 补充单元测试 | TODO-5 | completed |
| TODO-7 | implement | 更新 changelog 片段与索引文档（切片 `__index__`） | TODO-5 | completed |
| TODO-8 | ci_test | 执行 rule_review 与 unit_test 验证切片 `__index__` 变更 | TODO-6, TODO-7 | completed |
| TODO-9 | implement | 为 `__int__`-only（无 `__index__`）对象补充单元测试 | TODO-5 | completed |
| TODO-10 | implement | 补充 `__getitem__` docstring 与索引文档的新行为/边界/兼容性示例（仅文档） | — | pending |
| TODO-11 | ci_test | 本地 review 并执行 doc-only 轮次单元测试 | TODO-10 | pending |

TODO-1~TODO-9 依据既有 implement（succeeded，TODO-9 implemented）与 ci_test（rule_review/unit_test passed，
exit 0，165 passed）成功证据标记为 completed；TODO-10/TODO-11 为本轮（REQ-8，仅文档）新增，状态 pending；
无 AB/CD TODO（用户未要求）。

## 5. 依赖与约束

- 测试依赖：仅通过 `mktemp -d` 创建临时目录并以 `pip install --target "$test_deps" "pytest>=8,<10"`
  隔离安装，该目录作为 `$test_deps` 供测试命令使用。
- 本轮验证命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
  （`-o addopts=` 清空项目 addopts，`tests/test_compare.py` 与 `tests/test_index.py` 一并回归）。
- 累计允许变更路径：`src/semver/version.py`、`tests/test_index.py`、`changelog.d/`、
  `docs/usage/access-parts-through-index.rst`；其余文件禁止修改。
- 本轮（REQ-8）范围收敛为仅文档：`allowed_change_paths_this_round` 仅 `src/semver/version.py`（仅限
  `__getitem__` docstring）与 `docs/usage/access-parts-through-index.rst`；不新增功能。
- 本轮 CI 子阶段：rule_review、unit_test；compile/deploy/functional_test 不执行。
- 测试完整性约束：不跳过旧用例、不放松既有断言、不使用真实外部服务（仅本地隔离安装 pytest）。
- 无 AB/CD TODO，无需人工确认。

## 6. 实现要点（供 implement 参考）

在 `Version.__getitem__` 中，对 `slice` 分支在负下标校验前归一化起点/终点：

- 非 `slice` 下标：保持既有 `index = operator.index(index); index = slice(index, index + 1)`（REQ-1）。
- `slice` 下标：`start = operator.index(index.start) if index.start is not None else None`，
  `stop = operator.index(index.stop) if index.stop is not None else None`，
  并用 `slice(start, stop, index.step)` 重建，`step` 原样透传（REQ-5）。
- 归一化后复用既有负下标校验、`to_tuple()[slice]` 过滤 `None`、`len(part) == 1` 返回标量 / 空结果抛
  `IndexError('Version part undefined')` 的逻辑。
- `operator.index` 对实现 `__index__` 的对象调用 `__index__()`，对无 `__index__` 或返回非 int 时抛 `TypeError`；
  仅实现 `__int__()` 的对象不会通过 `operator.index`，作为下标或切片 start/stop 时抛 `TypeError`（REQ-6）。
- 本轮（REQ-8）仅改文档：`__getitem__` docstring 与索引文档需明确「`__index__` 与普通整数等价、
  切片边界同样受支持、负位置仍被拒绝」并附兼容性示例；不改 docstring 之外的任何实现逻辑。
