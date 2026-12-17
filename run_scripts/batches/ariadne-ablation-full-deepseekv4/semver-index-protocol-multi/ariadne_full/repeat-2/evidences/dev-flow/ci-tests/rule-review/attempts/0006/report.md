# 本地 review（复核）：Version 下标与切片支持标准索引协议（__index__）及边界语义

- plan_id：`semver-index-protocol-multi`
- 阶段：`rule_review`
- attempt：`0006`（本轮复核，fresh 计算快照）
- review 范围：`.`（工作区根），对照基线 `artifacts/dev-flow/worktree/baseline.json`
- 结论：**passed**（四项复核全部通过，未发现缺陷）

## 1. 变更范围核验（复核项 1）

`git status --porcelain` + `git diff --name-only` 结果：

| 状态 | 文件 | 是否允许 |
| --- | --- | --- |
| modified | `src/semver/version.py` | 是（生产实现允许文件，约束 C-1） |
| modified | `tests/test_index.py` | 是（测试允许文件，约束 C-2） |
| added (untracked) | `changelog.d/503.bugfix.rst` | 是（changelog bugfix newsfragment，约束 C-3） |

框架目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`.dev_sim_data/`、`.benchmarks/`）为运行框架/产物，非业务变更。

受保护文件核验（输出为空，均**未改动**）：

```
git diff --name-only -- pyproject.toml uv.lock setup.cfg tox.ini .pytest.ini \
  MANIFEST.in src/semver/__init__.py src/semver/_deprecated.py \
  src/semver/_types.py src/semver/cli.py src/semver/_converters.py \
  tests/test_compare.py docs/usage/access-parts-through-index.rst
```

依赖与构建配置未改；`docs/usage/access-parts-through-index.rst` 未改（该文档以整数/None 描述下标与切片语义，`__index__` 对象经 `operator.index` 规范化为其返回整数，语义等价，无需更新）。

## 2. 行为 review（复核项 2，src/semver/version.py:616-696）

- **非 slice 下标**：`index = operator.index(index)` → `slice(index, index+1)`。int 返回自身，`__index__` 对象返回 `obj.__index__()`，行为与同整数下标一致。
- **slice 下标**：start/stop 非 `None` 时 `operator.index(...)` 规范化为 int，`None` 保持缺省语义，`step` 原样透传（`slice(start, stop, index.step)`）。与同整数起止切片结果一致。
- **实测核验**：`v[Idx(i)] == v[i]`（i=0..4）、`v[Idx(0):Idx(5)] == v[0:5]`、`v[Idx(0):Idx(5):2] == v[0:5:2]`、`v[None:Idx(5)] == v[0:5]`、`v[Idx(0):None] == v[0:5]` 全部通过。

## 3. 边界一致性（复核项 3）

- **负索引限制保持不变**：规范化后的负 start/stop（含 `__index__()` 返回负数）进入既有 `index.start < 0 or index.stop < 0` 检查 → `IndexError("Version index cannot be negative")`。负 step 不被该检查拦截，`v[5:0:-2] == ("build.0", 3)` 保持。
- **仅 `__int__` 对象与其他非索引类型抛 TypeError**：`operator.index` 只接受 int 或实现 `__index__` 的对象，不回退到 `__int__`；`IntOnly(0)`、`1.5`、`"0"`、`None` 作直接下标，以及 `slice(IntOnly(0),3)`、`slice(0,IntOnly(3))`、`slice(1.5,3)`、`slice(0,1.5)`、`slice("0",3)`、`slice(0,"3")` 均抛 `TypeError`。
- **缺失版本部分抛 IndexError**：`v2[Idx(3)]`、`v2[Idx(4)]`、`v2[slice(Idx(3),Idx(5))]` 及同整数 `v2[3]`、`v2[4]`、`v2[slice(3,5)]` 均抛 `IndexError("Version part undefined")`。
- **step/缺省起止/单元素语义保留**：`step` 原样透传；`None`/缺省起止语义不变；单元素切片返回标量（`v2[Idx(0):Idx(1)] == 1`，非 `(1,)`）。

实测核验脚本 `ALL REVIEW SANITY CHECKS PASSED`。

## 4. 测试与文档一致性（复核项 4）

- `tests/test_index.py` 新增回归用例覆盖三类场景（`Idx.__index__` 直接下标、切片 start/stop `__index__`、`IntOnly`/非索引类型 TypeError），以及负 `__index__` IndexError、缺失部分 IndexError 边界；由指定 pytest 命令实际收集并运行（90 用例，无 skip/skipif/xfail/过滤）。
- `src/semver/version.py` 的 `__getitem__` docstring 明确说明：(1) 实现 `__index__` 的对象与普通整数下标等价、经 `operator.index` 规范化；(2) 切片 start/stop 同样支持 `__index__`（None 缺省、step 保留）；(3) 负位置（负直接下标、负切片 start/stop、含 `__index__` 返回负数）仍抛 `IndexError("Version index cannot be negative")`。并提供对应兼容示例（`Idx` 直接下标等价、`Idx` 切片等价、负位置拒绝）。
- docstring 中 doctest 示例经 `doctest.run_docstring_examples` 实际运行无失败（`doctest examples OK`）。
- 测试断言与 docstring 描述无矛盾：docstring 说负位置拒绝 ↔ 测试 `test_*_negative_*` 断言 `IndexError("Version index cannot be negative")`；docstring 说 `__index__` 等价 ↔ 测试 `test_index_object_is_equivalent_to_same_int`、`test_slice_index_object_is_equivalent_to_same_int`；非索引/仅 `__int__` 抛 TypeError ↔ 测试 `test_*_type_error_*`。

## 5. 结论

复核项 1-4 全部通过：改动仅落在允许范围，依赖与不相关行为未改，负索引限制保持，`__index__` 与普通整数等价、切片 start/stop 支持 `__index__`，仅 `__int__`/非索引类型仍 TypeError、缺失部分仍 IndexError，step/缺省起止/单元素语义未回归，测试与 docstring/索引文档描述一致无矛盾。`rule_review = passed`。
