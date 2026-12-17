# 本地 review：全量 CI 的 rule_review（候选版本索引协议）

- plan_id：`semver-index-protocol`
- 阶段：`rule_review`
- attempt：`0005`（全量 CI 轮，覆盖 rule_review → unit_test → simulated_compile → deploy → functional_test）
- 结论：**passed**

## 1. 变更范围核验

`git status --porcelain` + `git diff --name-only` 与 review 快照 manifest 对比：

| 状态 | 文件 | 是否允许 |
| --- | --- | --- |
| modified | `src/semver/version.py` | 是（必需路径） |
| modified | `tests/test_index.py` | 是（必需路径） |
| added (untracked) | `changelog.d/513.feature.rst` | 是（允许附加路径） |
| modified | `docs/usage/access-parts-through-index.rst` | 是（允许附加路径） |

review 快照（`461a4ce8…`，entry_count=128）相对基线（`6a9be36c…`，entry_count=127）的 manifest 差异仅：
- ADDED：`changelog.d/513.feature.rst`
- CHANGED：`docs/usage/access-parts-through-index.rst`、`src/semver/version.py`、`tests/test_index.py`
- REMOVED：无

`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`.dev_sim_data/` 为运行框架/产物目录，不属于业务变更；`.pytest_cache/`、`.coverage`、`__pycache__/` 为生成缓存，按 plan.json revision 6 的 `snapshot_scope_policy`（排除编译产物、缓存、临时测试环境与报告）从 review 快照排除（本次已同步更新 `artifacts/dev-flow/worktree/scope.json` 的 review exclude，并记录原因）。

禁止路径（`pyproject.toml`、`uv.lock`、`tox.ini`、`.pytest.ini`、`setup.cfg`、`.coveragerc`、`src/semver/_types.py`、`src/semver/__init__.py`、`src/semver/_deprecated.py`、`src/semver/cli.py`、`tests/test_compare.py` 及其他未列测试文件、依赖/锁文件/CI 配置）均未改动；依赖未变（仅标准库 `operator` 与 `typing.SupportsIndex` 新增引用，无新增项目依赖）。

## 2. 行为规则核验

### 2.1 保留负索引限制（IndexError）
`src/semver/version.py:681-687`：直接下标经 `operator.index` 归一化后为负、或 slice 起止归一化后为负，统一抛 `IndexError("Version index cannot be negative")`，无 Python 序列负索引回绕；既有负 int 下标与负 slice 边界拒绝行为保持不变。✔

### 2.2 slice start/stop 的 `__index__` 归一化
`src/semver/version.py:678-683`：slice 分支对非 None 的 `start`/`stop` 执行 `operator.index`，None 保持缺省；仅 `start`/`stop` 归一化，`step` 不参与归一化。✔

### 2.3 步长透传（step preserved as-is）
`src/semver/version.py:683`：`index = slice(start, stop, index.step)`，`step` 原样透传（含负 step），不参与归一化与负索引检查。✔

### 2.4 缺省起止与单元素规则保留
`src/semver/version.py:679-680`：`None if index.start is None else operator.index(...)`，缺省起止语义保留；`src/semver/version.py:695-696`：`len(part) == 1` 返回标量而非元组，单元素规则保留。✔

### 2.5 严格区分 `__index__` 与 `__int__`（无 int()/__int__ 回退）
统一使用 `operator.index`（非 `int()` / `__int__()`）。`operator.index` 仅接受实现 `__index__` 的对象（含 int 及其子类 bool），对仅实现 `__int__` 的对象（`IntOnly()`）与 `float`/`str` 等非索引类型抛 `TypeError`。`IndexAndIntLike`（`__index__` 与 `__int__` 冲突）证明取值来自 `__index__`。✔

### 2.6 缺失版本部分仍拒绝
`src/semver/version.py:691-698`：过滤 None 后为空抛 `IndexError("Version part undefined")`，不返回 None、不静默跳过。✔

## 3. 测试与说明一致性

- `tests/test_index.py`：既有 int/bool/slice 用例未删、未跳（无 skip/xfail）、未弱化；新增 `IndexLike`/`IndexAndIntLike`/`IntOnly` 及直接下标/slice 起止 `__index__`、仅 `__int__` 错误输入回归，均能被指定 UT 命令实际收集执行；未使用真实外部服务。
- `changelog.d/513.feature.rst` 与 `docs/usage/access-parts-through-index.rst` 说明与实现一致（`__index__` 直接下标等价、slice 起止 `__index__` 归一化、step 原样保留、负位置拒绝）。
- `Version.__getitem__` docstring 仅追加说明与例子，未改代码逻辑、异常消息、返回规则、测试或依赖。

## 4. 快照

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45` |
| review_snapshot | `461a4ce8cb561133ce2ffd9a1dfd6d60fd28c585d0a56e9018fccc087d664da7` |
| source_snapshot | `015746473f157dd43ea4ebdb333d560dce6a2b60622700aac2afb5c375d03328` |
| test_snapshot | `c65dd89f70b57c4b0b3c3bbaa542d7c249293b7f9d76a3b2b89032088e6db909` |
| candidate_snapshot (T9，按相同源码范围) | `5d1842629d30a6a624ce5f28a01ad940012bb61ddcf73ef9c6d0d250a5318cae` |

`source_snapshot` 与 `test_snapshot` 与上一轮已审核候选（ci.json/result.json 记录值）逐字节一致，证明本候选与已审核候选相同（T8 == T9 内容，仅 review 快照口径按 revision 6 排除缓存后重算为 `461a4ce8…`）。

## 5. 结论

变更仅限 4 个允许文件，负索引限制、slice 起止 `__index__` 归一化、步长透传、缺省起止与单元素规则、`__index__`/`__int__` 严格区分（禁止 int()/__int__ 回退）、缺失版本部分拒绝均满足。`rule_review = passed`。
