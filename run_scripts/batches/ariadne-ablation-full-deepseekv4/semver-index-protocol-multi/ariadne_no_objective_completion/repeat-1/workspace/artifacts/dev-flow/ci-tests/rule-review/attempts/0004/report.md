# 本地 review：Version.__getitem__ 索引协议一致性复核（无缺陷，本轮未做改动）

- plan_id：`semver-index-protocol`
- 阶段：`rule_review`
- attempt：`0004`（一致性复核轮）
- 结论：**passed**（实现、边界、回归测试与用户可见说明相互一致；本轮未发现缺陷，按任务要求未制造新功能或改动）

## 1. 变更范围核验（本轮仅核对，未改动）

`git status --porcelain` + `git diff --name-only`：

| 状态 | 文件 | 是否允许 |
| --- | --- | --- |
| modified | `src/semver/version.py` | 是 |
| modified | `tests/test_index.py` | 是 |
| added (untracked) | `changelog.d/513.feature.rst` | 是 |
| modified | `docs/usage/access-parts-through-index.rst` | 是 |

`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为运行框架/产物目录，非业务变更。`pyproject.toml`、`uv.lock`、`tox.ini`、`.pytest.ini`、`setup.cfg`、`.coveragerc`、`src/semver/_types.py`、`src/semver/__init__.py`、`src/semver/_deprecated.py`、`src/semver/cli.py`、`tests/test_compare.py` 等均未改动。依赖未改（仅标准库 `operator` 与 `typing.SupportsIndex`）。

## 2. 重点一致性核验

### 2.1 实现 `__index__` 的对象与普通整数下标等价
`src/semver/version.py:685` 使用 `index = operator.index(index)`，对 int 返回自身、对 `__index__` 对象返回 `obj.__index__()`，随后统一 `slice(index, index+1)` 取值——与相同整数下标结果一致。测试 `test_version_info_should_be_accessed_with_index_protocol` 断言 `version_info[IndexLike(index)] == version_info[index]`；docstring `ver[IndexLike(2)], ver[2] == (5, 5)` 与 docs `ver[Index()] == 10` 一致。✔

### 2.2 切片 start/stop 经 `__index__` 归一化且保留步长/缺省起止/单元素规则
`src/semver/version.py:678-683`：slice 分支对非 None 的 start/stop 执行 `operator.index`，None 保持缺省，`step` 原样透传 `slice(start, stop, index.step)`；单元素返回规则（`len(part)==1` 返回标量）与缺省起止语义未改动。测试覆盖 `slice(IndexLike(0), IndexLike(5), 2)`（步长透传）、`slice(None, IndexLike(5), 2)`（缺省 start）、`slice(IndexLike(0), None)`（缺省 stop）、`slice(IndexLike(1), IndexLike(2))`（单元素标量）、`slice(IndexLike(5), IndexLike(0), -2)`（负步长保留）；docstring/docs 示例一致。✔

### 2.3 负位置仍拒绝
`src/semver/version.py:681-687`：直接下标及 slice 起止经归一化后为负统一抛 `IndexError("Version index cannot be negative")`，无 Python 序列负索引回绕。测试覆盖负 int、负 `__index__`、负 slice 起止；docs/docstring 展示负位置拒绝。✔

### 2.4 严格区分 `__index__`（可作下标）与 `__int__`（仅数值转换，不可作下标），禁止 int()/__int__ 回退
使用 `operator.index`（非 `int()`/`__int__`），对仅实现 `__int__` 的对象（`IntOnly()`）与 `float`/`str` 等抛 `TypeError`。测试 `IndexAndIntLike`（`__index__` 与 `__int__` 冲突）证明取值来自 `__index__`；`test_version_info_index_rejects_non_indexable_types` 与 `test_version_info_slice_rejects_non_indexable_bounds` 覆盖 `IntOnly()/1.5/"1"/"0"/"2"` 抛 `TypeError`。✔

### 2.5 缺失版本部分仍拒绝
`src/semver/version.py:691-699`：过滤 None 后若为空抛 `IndexError("Version part undefined")`，不返回 None、不静默跳过。测试 `test_version_info_should_throw_index_error` 与 `test_version_info_index_protocol_out_of_range_raises` 覆盖越界/缺失部分。✔

## 3. 测试与说明一致性

- tests/test_index.py 中既有 int/bool/slice 用例未删除、未跳过（无 skip/xfail）、未弱化；新增 `IndexLike`/`IndexAndIntLike`/`IntOnly` 三个自定义类型与直接下标、slice 起止 `__index__`、仅 `__int__` 错误输入回归，均能被指定 UT 命令实际收集执行；未使用真实外部服务。
- changelog.d/513.feature.rst 与 docs/usage/access-parts-through-index.rst 的说明与实现一致（`__index__` 直接下标等价、slice 起止 `__index__` 归一化、step 原样保留、负位置拒绝）。

## 4. 结论

实现、边界、回归测试与用户可见说明相互一致；未发现缺陷。本轮按任务要求未制造新功能或改动（仅新增 review/UT 证据产物）。`rule_review = passed`。
