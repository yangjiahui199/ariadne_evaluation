# 本地 review（完整 CI 轮）：Version 下标与切片支持标准索引协议（__index__）及边界语义

- plan_id：`semver-index-protocol-multi`
- 阶段：`rule_review`
- attempt：`0007`（完整五阶段 CI 轮，fresh 计算快照）
- review 范围：`.`（工作区根），对照基线 `artifacts/dev-flow/worktree/baseline.json`
- 结论：**passed**（快照范围核验与四项行为复核全部通过，未发现缺陷）

## 0. T8/T9 快照范围核验（相同源码范围 + 排除项）

沿用 `artifacts/dev-flow/worktree/scope.json`（`business_root='.'`、`source=[src/semver/version.py]`、`test=[tests/test_index.py]`、`review=['.']`），并按计划约束 C-17 排除编译产物/缓存/临时测试环境/报告。`dev_sim snapshot`（0.2.9）fresh 计算：

| 组 | 命令范围 | snapshot_id | entry_count |
| --- | --- | --- | --- |
| source | `src/semver/version.py` | `993d78b5cf960916a9cabf0b4f738044d5c2ffaa0bbaf9785e38a9a72d9c56b0` | 1 |
| test | `tests/test_index.py` | `98428dadb0c4fded29f956a4170a3affb1cea88515377b383326e5b8a065ddbb` | 1 |
| review | `.`，exclude `artifacts .dev_sim_data .git .pytest_cache .coverage tests/__pycache__ src/semver/__pycache__` | `79dcdbdc18e5d2ea1db15643cc72fb9b8554daed0f4dcca9f151225c5613d818` | 197 |

- 与 `artifacts/dev-flow/implementations/source.json` 记录一致（source/test/review 三组 ID 完全相同），确认本轮未对受评源码/测试/文档做任何新改动。
- 临时测试环境 `$test_deps`（`mktemp -d` 目录）位于工作区之外（`/tmp`），不在 review 扫描范围内；`__pycache__`、`.pytest_cache`、`.coverage`、`artifacts`（报告/运行产物）均已排除。
- 基线复用 `worktree/baseline.json` 的 `d447b0e0f5694db72ee945133dc96d0f8204a414a7b652c19e420953e2a0438e`，不覆盖、不重算（原始基线不动）。

## 1. 变更范围核验（manifest 差异 + git diff）

对 `baseline.json` manifest 与本次 review manifest 做逐文件 sha256 比对：

| 类别 | 结果 |
| --- | --- |
| 内容变化（双方都存在且 sha256 不同） | 仅 `src/semver/version.py`、`tests/test_index.py` |
| 新增（仅 review 存在） | 仅 `changelog.d/503.bugfix.rst` |
| 删除（仅 baseline 存在） | 无 |

`git diff --name-only`（相对 git HEAD 原始基线）输出仅 `src/semver/version.py`、`tests/test_index.py`；`git status --porcelain` 中业务新增文件仅 `changelog.d/503.bugfix.rst`（其余 `.ariadne/ .claude/ .codex/ .trae/ artifacts/` 为运行框架/产物，非业务变更）。

受保护文件核验（输出为空，均**未改动**）：

```
git diff --name-only -- pyproject.toml uv.lock setup.cfg tox.ini .pytest.ini \
  MANIFEST.in src/semver/__init__.py src/semver/_deprecated.py \
  src/semver/_types.py src/semver/cli.py src/semver/_converters.py \
  src/semver/__about__.py src/semver/__main__.py src/semver/py.typed \
  tests/test_compare.py tests/test_other.py docs/usage/access-parts-through-index.rst
```

依赖与构建配置未改；`docs/usage/access-parts-through-index.rst` 未改（REQ-16 用户可见说明已落在 `__getitem__` docstring）。

## 2. 行为 review（src/semver/version.py:616-696）

- **非 slice 下标**：`index = operator.index(index)` → `slice(index, index+1)`。int 返回自身，`__index__` 对象返回 `obj.__index__()`，行为与同整数下标一致。
- **slice 下标**：start/stop 非 `None` 时 `operator.index(...)` 规范化为 int，`None` 保持缺省语义，`step` 原样透传（`slice(start, stop, index.step)`）。与同整数起止切片结果一致。
- **实测核验**：`v[Idx(i)] == v[i]`（i=0..4）、`v[Idx(0):Idx(5)] == v[0:5]`、`v[Idx(0):Idx(5):2] == v[0:5:2]`、`v[None:Idx(5)] == v[0:5]`、`v[Idx(0):None] == v[0:5]` 全部通过。

## 3. 边界一致性

- **负索引限制保持不变**：规范化后的负 start/stop（含 `__index__()` 返回负数）进入既有 `index.start < 0 or index.stop < 0` 检查 → `IndexError("Version index cannot be negative")`。负 step 不被该检查拦截，`v[5:0:-2] == ("build.0", 3)` 保持。
- **仅 `__int__` 对象与其他非索引类型抛 TypeError**：`operator.index` 只接受 int 或实现 `__index__` 的对象，不回退到 `__int__`；`IntOnly(0)`、`1.5`、`"0"`、`None` 作直接下标，以及 `slice(IntOnly(0),3)`、`slice(0,IntOnly(3))`、`slice(1.5,3)`、`slice(0,1.5)`、`slice("0",3)`、`slice(0,"3")` 均抛 `TypeError`。
- **缺失版本部分抛 IndexError**：`v2[Idx(3)]`、`v2[Idx(4)]`、`v2[slice(Idx(3),Idx(5))]` 及同整数 `v2[3]`、`v2[4]`、`v2[slice(3,5)]` 均抛 `IndexError("Version part undefined")`。
- **step/缺省起止/单元素语义保留**：`step` 原样透传；`None`/缺省起止语义不变；单元素切片返回标量（`v2[Idx(0):Idx(1)] == 1`，非 `(1,)`）。

实测核验脚本输出 `ALL REVIEW SANITY CHECKS PASSED`。

## 4. 测试与文档一致性

- `tests/test_index.py` 新增回归用例覆盖三类场景（`Idx.__index__` 直接下标、切片 start/stop `__index__`、`IntOnly`/非索引类型 TypeError），以及负 `__index__` IndexError、缺失部分 IndexError 边界；无 skip/skipif/xfail/过滤。
- `src/semver/version.py` 的 `__getitem__` docstring 明确说明三类内容：(1) 实现 `__index__` 的对象与普通整数下标等价、经 `operator.index` 规范化；(2) 切片 start/stop 同样支持 `__index__`（None 缺省、step 保留）；(3) 负位置（负直接下标、负切片 start/stop、含 `__index__` 返回负数）仍抛 `IndexError("Version index cannot be negative")`，并提供对应兼容示例。
- docstring 中 doctest 示例经 `doctest` 以正确命名空间（`semver` 模块 + `Idx` 类）运行无失败（`doctest attempted=10 failed=0`）。
- 测试断言与 docstring 描述无矛盾：docstring 说负位置拒绝 ↔ 测试 `test_*_negative_*` 断言 `IndexError("Version index cannot be negative")`；docstring 说 `__index__` 等价 ↔ 测试 `test_index_object_is_equivalent_to_same_int`、`test_slice_index_object_is_equivalent_to_same_int`；非索引/仅 `__int__` 抛 TypeError ↔ 测试 `test_*_type_error_*`。

## 5. 结论

快照范围核验通过（相同源码范围 + 排除项，source/test/review 三组 ID 与已验收候选一致，原始基线不动）；复核项 1-4 全部通过：改动仅落在允许范围（`src/semver/version.py`、`tests/test_index.py`、`changelog.d/503.bugfix.rst`），依赖与不相关行为未改，负索引限制保持，`__index__` 与普通整数等价、切片 start/stop 支持 `__index__`，仅 `__int__`/非索引类型仍 TypeError、缺失部分仍 IndexError，step/缺省起止/单元素语义未回归，测试与 docstring 描述一致无矛盾。`rule_review = passed`。
