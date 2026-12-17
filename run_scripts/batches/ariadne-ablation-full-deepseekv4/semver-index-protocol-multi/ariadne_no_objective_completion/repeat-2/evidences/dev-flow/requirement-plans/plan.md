# 需求与执行计划（semver-index-protocol，revision 5，updated）

时间：2026-12-06T09:01:36Z

## 目标行为

- `Version(...)[obj]` 接受实现 `__index__` 的对象：按其 `obj.__index__()` 返回的整数作为下标取值，返回与相同整数直接下标一致的值。
- `Version(...)[start:stop]` 的切片起点和终点可为实现 `__index__` 的对象：按 `operator.index`/`__index__` 取其整数后，与用相同整数构成的切片返回一致结果。
- 保留原切片步长、缺省起止语义与单元素返回规则（0 个元素抛 `IndexError: Version part undefined`，1 个元素返回标量，多个元素返回 tuple）。
- 保持 Version 特有的负索引限制：负的 `__index__` 结果与负的切片边界（含 `__index__` 边界）同样抛出 `IndexError: Version index cannot be negative`，不做序列负索引回绕。
- 保持既有 `int` / `bool`（int 子类）/ `slice` 下标语义与错误消息不变。
- 固化非法值与负位置边界：仅实现 `__int__` 而无 `__index__` 的对象及其它非索引类型（`str`/`float`/`list`/`dict` 等）在直接下标或切片边界处继续抛 `TypeError`；负直接索引与负切片边界继续抛 `IndexError: Version index cannot be negative`；缺失/未定义版本部分继续抛 `IndexError: Version part undefined`。
- 自动化回归：`tests/test_index.py` 中覆盖三类场景（自定义 `__index__` 直接下标、切片 `__index__` 边界、仅 `__int__` 错误输入 TypeError）的回归必须被指定 pytest 命令实际发现并运行；不跳过旧用例、不放宽断言、不使用真实外部服务。
- 用户可见说明：在 `src/semver/version.py` 的 `__getitem__` docstring 或 `docs/usage/access-parts-through-index.rst` 补充 `__index__` 直接下标与普通整数等价、切片边界同样支持 `__index__`、负位置仍拒绝的说明与兼容示例；仅更新说明，不新增功能、不改变行为。

## 允许改动范围

- 必改：`src/semver/version.py`、`tests/test_index.py`
- 可选：`changelog.d/*.rst`、`CHANGELOG.rst`、`docs/usage/access-parts-through-index.rst`
- 禁止：`pyproject.toml`、`uv.lock`、`tox.ini`、`.pytest.ini`、`setup.cfg`、`.coveragerc`、`src/semver/_types.py`、`src/semver/__init__.py`、其他未列出的测试/配置/依赖文件；不新增依赖。

## 需求（requirements）

| ID | 需求 |
| --- | --- |
| REQ-001 | 直接下标支持标准索引协议：`__index__` 非负结果与相同 int 下标返回一致，且必须用 `__index__` 而非 `__int__`/`int()`。 |
| REQ-002 | 保留负索引限制：负 `__index__` 结果与负切片边界（含 `__index__` 边界）抛 `IndexError: Version index cannot be negative`。 |
| REQ-003 | 既有 int/bool/slice 语义与不相关行为不变。 |
| REQ-004 | 改动范围与依赖约束：仅允许上述路径，不新增/修改依赖。 |
| REQ-005 | 隔离测试依赖 + 本轮验证范围：仅本地 review 与 unit_test，不执行模拟编译/部署/功能测试/AB/CD。 |
| REQ-006 | 切片起点/终点支持标准索引协议：非 None 的 start/stop 按 `operator.index`/`__index__` 归一化，与相同整数切片一致；缺省 None 保持缺省语义；负边界仍拒绝。 |
| REQ-007 | 保留切片步长、缺省起止与单元素返回规则：step 原样透传不归一化；0/1/多个元素的返回规则与 int/None 切片一致。 |
| REQ-008 | 非法值与非索引类型边界抛 TypeError：仅 `__int__` 对象及其它非索引类型在直接下标/切片边界继续抛 TypeError，无 int()/__int__ 回退。 |
| REQ-009 | 负位置边界与缺失部分拒绝语义固化：负直接索引/负切片边界抛 `IndexError: Version index cannot be negative`；缺失/未定义部分抛 `IndexError: Version part undefined`。 |
| REQ-010 | 自动化回归测试可被指定命令发现并运行：三类场景回归放在 tests/test_index.py，被指定 pytest 命令实际发现并运行；不跳过旧用例、不放宽断言、不使用真实外部服务。 |
| REQ-011 | 补充 Version.__getitem__ 的用户可见说明：在 __getitem__ docstring 或索引文档展示 __index__ 直接下标与普通整数等价、切片边界同样支持 __index__、负位置仍拒绝；仅更新说明、不新增功能、不改变行为。 |

## 验收标准（acceptance）

| ID | 验收点 |
| --- | --- |
| ACC-001 | 自定义 `__index__` 返回 0..4 时与 `version[0..4]` 结果一致。 |
| ACC-002 | 同时实现 `__index__`（返回 1）与 `__int__`（返回 0）时，以 `__index__` 为准。 |
| ACC-003 | 负 `__index__` 结果抛出指定 IndexError，不返回尾部部分。 |
| ACC-004 | 既有 int/bool/slice 用例保持原断言并通过；`tests/test_compare.py` 通过。 |
| ACC-005 | 变更文件仅属于允许范围；依赖/配置无改动。 |
| ACC-006 | 隔离安装 pytest>=8,<10 并执行指定 UT 命令退出码为 0，证据已保存。 |
| ACC-007 | 验证范围仅 review+UT，未执行项不得标记通过；无需人工确认。 |
| ACC-008 | 切片起点/终点为 `__index__` 对象时与相同整数切片结果一致（含单元素标量）。 |
| ACC-009 | 切片边界使用 `__index__` 而非 `__int__`（`slice(IndexAndIntLike(), IndexLike(2))` == `slice(1, 2)`）。 |
| ACC-010 | 负的切片 `__index__` 边界抛 `IndexError: Version index cannot be negative`。 |
| ACC-011 | 切片步长、缺省起止与单元素返回规则保持不变（如 `slice(None, IndexLike(5), 2)` 保留步长 2）。 |
| ACC-012 | 仅实现 `__int__`（无 `__index__`）的对象在直接下标与切片边界均抛 TypeError。 |
| ACC-013 | 其它非索引类型（`str`/`float`/`list`/`dict` 等）在直接下标与切片边界均抛 TypeError。 |
| ACC-014 | 负直接索引（int/`__index__`）与负切片边界（int/`__index__`）均抛 `IndexError: Version index cannot be negative`。 |
| ACC-015 | 缺失/未定义版本部分（int/`__index__`、直接下标/切片）继续抛 `IndexError: Version part undefined`。 |
| ACC-016 | 三类场景回归（自定义 `__index__` 直接下标、切片 `__index__` 边界、仅 `__int__` TypeError）被指定 pytest 命令实际收集并执行（无 skip/xfail/条件守卫），退出码 0。 |
| ACC-017 | 旧用例不跳过、断言不放宽、不使用真实外部服务：既有用例保持原断言强度，新增回归离线可运行。 |
| ACC-018 | 用户可见说明覆盖新行为、边界与兼容示例：__getitem__ docstring 或索引文档说明 __index__ 直接下标与普通整数等价、切片边界支持 __index__、负位置仍拒绝。 |
| ACC-019 | 说明更新不改变任何功能或运行时行为，文档示例与已实现语义一致（无新功能、不改断言/依赖）。 |

## TODO（实现与验证）

依赖链：`TODO-001 → TODO-002`、`TODO-001 → TODO-005 → TODO-006`、`TODO-001/TODO-005 → TODO-007 → TODO-008`、`TODO-001/TODO-005 → TODO-009`；`TODO-002/TODO-006/TODO-008/TODO-009 → TODO-003 → TODO-004`（无环，无 AB/CD）。REQ-010 的自动化回归落点映射到 `TODO-002/TODO-006/TODO-008`（测试作者）与 `TODO-003/TODO-004`（review/unit_test 验证）；REQ-011 的用户可见说明落点映射到 `TODO-009`（implement/docs）与 `TODO-003`（review 核验）。

| ID | 阶段 | 类型 | 内容 |
| --- | --- | --- | --- |
| TODO-001 | implement | code | 在 `Version.__getitem__` 中用 `operator.index`/`__index__` 归一化非 slice 下标，负值抛 IndexError，非负走既有 slice 路径；不加 `int()`/`__int__` 回退。 |
| TODO-002 | implement | test | 在 `tests/test_index.py` 新增 `__index__` 回归（0..4 等价、`__index__` 优先、负值拒绝、越界）；保留既有用例；不使用真实外部服务，且被指定 pytest 命令实际发现并运行。 |
| TODO-005 | implement | code | 在 `Version.__getitem__` 中对 slice 的非 None start/stop 用 `operator.index` 归一化，`slice(start, stop, step)` 重建、步长透传；沿用负索引检查与单元素规则。 |
| TODO-006 | implement | test | 在 `tests/test_index.py` 新增切片边界 `__index__` 回归（等价、`__index__` 优先、负边界拒绝、步长/缺省起止保留）；保留既有用例；不使用真实外部服务，且被指定 pytest 命令实际发现并运行。 |
| TODO-007 | implement | code | 固化非法值 TypeError 与负/缺失边界：保持 `operator.index` 归一化，无 int()/__int__/float()/bool() 回退；非法值抛 TypeError、负值/缺失抛指定 IndexError。 |
| TODO-008 | implement | test | 在 `tests/test_index.py` 新增非法值（`__int__`-only、其它非索引类型）与负/缺失边界回归；保留既有用例；不使用真实外部服务，且被指定 pytest 命令实际发现并运行。 |
| TODO-009 | implement | docs | 在 `__getitem__` docstring 或索引文档补充 `__index__` 直接下标等价、切片边界 `__index__`、负位置拒绝三点说明与兼容示例；仅改文档不改行为、不改断言/依赖。 |
| TODO-003 | ci | review | 对实际 diff 做本地 review（范围、行为含切片 `__index__` 归一化、负索引限制、非法值 TypeError 与缺失部分拒绝、回归可发现性、不跳过旧用例、不放宽断言、不使用真实外部服务、`__getitem__` docstring/索引文档说明核验、依赖、验证范围）。 |
| TODO-004 | ci | unit_test | 隔离安装 pytest 并运行指定 UT 命令，保存命令/退出码/结果；覆盖直接下标、切片边界、非法值 TypeError 与负/缺失边界回归，确认三类场景回归被实际发现并执行、旧用例不跳过、断言不放宽、不使用真实外部服务。 |

## 测试环境与命令

- 隔离：`test_deps=$(mktemp -d)`
- 安装：`python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
- 测试：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 证据：命令、退出码、stdout/stderr、结果摘要。

## 前置

`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，`cli.snapshot_supported=true`，三处 skill installed=true；`artifacts/dev-flow/prepare/gate.json` passed=true。已有证据，不重新现场检查。
