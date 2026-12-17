# Rule Review — semver-index-protocol（attempt 0006，本轮完整五项 CI：rule_review + unit_test + compile + deploy + functional_test）

## 结论：通过（passed），无违规，无范围外变更

本轮对当前候选（`Version.__getitem__` 支持 `__index__` 协议、切片 `start`/`stop` 经 `operator.index` 归一化、`__int__`-only 对象抛 `TypeError`，以及 REQ-8 的用户可见文档说明）做本地规则 review。对照原始基线（worktree `baseline.json`，`snapshot_id=d447b0e0f5694db72ee945133dc96d0f8204a414a7b652c19e420953e2a0438e`）做 manifest 差异比对，无范围外变更，无违规。

## 1. 变更范围核对（REQ-3 / ACC-6）

`dev_sim snapshot --manifest` 对比 worktree 基线：

- 变更（3 个文件，内容哈希变化）：
  - `src/semver/version.py`（允许路径）
  - `tests/test_index.py`（允许路径）
  - `docs/usage/access-parts-through-index.rst`（允许路径）
- 新增（1 个文件）：
  - `changelog.d/pr513.feature.rst`（`changelog.d/` 允许路径）
- 删除：0 个；范围外变更：0 个。

全部落在计划累计允许变更路径内（`src/semver/version.py`、`tests/test_index.py`、`changelog.d/`、`docs/usage/access-parts-through-index.rst`）。`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工作流基础设施与产物，不属候选业务变更；`tests/test_compare.py` 及其它测试/源码文件未改动。`git HEAD=2ddf8c46d9fce442ffc1b6d4834620919c585033`。

## 2. `Version.__getitem__` 实现核对（REQ-1 / REQ-2 / REQ-5 / REQ-6，src/semver/version.py:616-686）

- 非 slice 下标：`index = operator.index(index); index = slice(index, index + 1)`，实现 `__index__` 的对象与整数下标走同一路径，结果等价（`self[obj] == self[obj.__index__()]`）。
- slice 下标：对非 None 的 `start`/`stop` 调用 `operator.index(...)` 重建 `slice(start, stop, index.step)`，`step` 原样透传，`None` 保持缺省语义。
- 负位置：重建后复用 `index.start < 0 or index.stop < 0` 校验 → `IndexError("Version index cannot be negative")`。
- 缺失部分：过滤 None 后空结果 → `IndexError("Version part undefined")`；长度 1 → 返回标量。
- `operator.index` 只调用 `__index__`、不回退 `int()`，故 `__int__`-only 对象与无 `__index__` 对象一样抛 `TypeError`（REQ-6）。
- `import operator` 为标准库，无新增运行时依赖；`typing.SupportsIndex` 需 Python>=3.8，项目 `requires-python>=3.10` 满足。

## 3. 测试一致性与覆盖核对（REQ-2 / REQ-7 / ACC-1~16）

`tests/test_index.py` 覆盖：既有整数下标、切片（含正/负 step）、越界、负索引用例全部保留，无跳过/改名/放宽（对 `tests/test_index.py` 的 diff 为纯新增）；新增 `__index__` 对象下标（正/越界/负）、`_BadIndexable`（`__index__` 返回非 int）→ `TypeError`、字符串下标 → `TypeError`；新增切片 `start`/`stop` 为 `__index__` 对象（双侧、单侧 None、正/负 step），并显式断言与等价整数切片一致；新增单元素切片返回标量、空切片 → `IndexError`、负切片边界 → `IndexError`、`_IntOnly`（仅 `__int__`）作下标与切片边界 → `TypeError`。

本轮以隔离依赖两次运行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`（见 unit-test attempt 0007），两次均退出码 0、165 passed；测试仅依赖本地隔离安装的 pytest，无真实外部服务。

## 4. 文档与 changelog 一致性核对（REQ-8 / ACC-17~20）

- `docs/usage/access-parts-through-index.rst`：明确 `__index__` 对象与普通整数下标等价（`ver[Index(2)] == ver[2]`）、切片 `start`/`stop` 经 `operator.index` 归一化（`None` 缺省、`step` 透传）、负位置抛 `IndexError('Version index cannot be negative')`、非索引对象抛 `TypeError`。与实现一致。
- `src/semver/version.py` `__getitem__` docstring：明确三点并附 `Index` 类可运行示例（`ver[Index(1)] == ver[1]`、`ver[slice(Index(0), Index(3))]`、负下标/负切片边界抛 IndexError）。
- `changelog.d/pr513.feature.rst`：说明 `__getitem__` 接受实现 `__index__` 的对象、slice `start`/`stop` 归一化方式，与实现一致。

## 5. 本轮范围

本轮为完整五项 CI：rule_review → unit_test → compile → deploy → functional_test。review 为本地规则核对；unit_test 为隔离依赖 pytest（两次）；compile 为本地 `python3 -m compileall -q src/semver` + 平台 `dev_sim compile`；deploy 为 `dev_sim deploy`（service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-test`）；functional_test 为 `dev_sim test`（suite=`semver-index-protocol-multi-regression`）。不执行 AB/CD（用户未要求）。

## 判定

`rule_review`: passed，无违规。
