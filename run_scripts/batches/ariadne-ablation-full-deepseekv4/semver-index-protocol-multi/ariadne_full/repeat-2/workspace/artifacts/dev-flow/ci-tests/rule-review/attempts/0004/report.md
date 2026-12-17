# 本地 review：Version 下标与切片支持标准索引协议（__index__）及边界语义

- plan_id：`semver-index-protocol-multi`
- 阶段：`rule_review`
- attempt：`0004`
- review 范围：`.`（工作区根），对照基线 `artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `d447b0e0…`）与当前 review_snapshot `83c5f788…`
- 结论：**passed**（范围合规、依赖未改、负索引限制保持、step/缺省起止/单元素规则未回归、直接下标与切片 `__index__` 语义正确、仅 `__int__`/非索引类型仍 TypeError、缺失部分仍 IndexError）

## 1. 变更范围核验

`git status --porcelain` + `git diff --name-only`：

| 状态 | 文件 | 是否允许 |
| --- | --- | --- |
| modified | `src/semver/version.py` | 是（生产实现允许文件） |
| modified | `tests/test_index.py` | 是（测试允许文件） |
| added (untracked) | `changelog.d/503.bugfix.rst` | 是（changelog bugfix newsfragment） |

框架目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为运行框架/产物，非业务变更。受保护文件核验：`git diff --name-only -- pyproject.toml uv.lock setup.cfg tox.ini .pytest.ini MANIFEST.in src/semver/__init__.py src/semver/_deprecated.py src/semver/_types.py src/semver/cli.py src/semver/_converters.py tests/test_compare.py` 输出为空，均**未改动**。依赖与构建配置未改。

`dev_sim snapshot` 复核（本次实测）：source `f2a7b235…`（`src/semver/version.py`，entry_count=1）、test `98428dad…`（`tests/test_index.py`，entry_count=1）、review `83c5f788…`（`.`，entry_count=197），与实现阶段记录一致，快照仍有效。

## 2. 代码行为 review（src/semver/version.py:616-658）

改动：非 slice 下标与 slice 的 start/stop 统一用 `operator.index` 规范化；None 保持缺省；step 原样透传。

- **非 slice 下标**：`index = operator.index(index)` → `slice(index, index+1)`。int 返回自身，`__index__` 对象返回 `obj.__index__()`，行为与同整数下标一致。
- **slice 下标**：start/stop 非 None 时 `operator.index(...)` 规范化为 int，None 保持缺省语义，step 原样透传（`slice(start, stop, index.step)`）。与同整数起止切片结果一致。
- **负索引限制保持不变**：规范化后的负 start/stop（含 `__index__()` 返回负数）进入既有 `index.start < 0 or index.stop < 0` 检查 → 抛 `IndexError("Version index cannot be negative")`。负 step 不被该检查拦截，`[5:0:-2]` 等负 step 语义保持。
- **单元素与未定义规则保持不变**：`self.to_tuple()[index]` 切片、过滤 None、`len(part)==1` 返回单元素、空则抛 `IndexError("Version part undefined")` 的既有逻辑未改动。
- **仅 `__int__` 对象与其他非索引类型**：`operator.index` 只接受 int 或实现 `__index__` 的对象，不回退到 `__int__`；对 float/str/None/仅 `__int__` 对象在直接下标或切片 start/stop 位置均抛 `TypeError`。

## 3. 依赖与不相关行为

- 依赖/构建配置未改（见第 1 节）。
- `tests/test_compare.py` 未改，作为回归只读；`tests/test_index.py` 既有用例未删除/弱化，新增用例仅追加在文件末尾。
- `docs/usage/access-parts-through-index.rst` 未改动（该文档以整数/切片描述下标语义，`__index__` 对象经 operator.index 规范化为其返回整数，语义等价，无需更新）。

## 4. 结论

改动仅落在允许范围（`src/semver/version.py`、`tests/test_index.py`、`changelog.d/503.bugfix.rst`），依赖与不相关行为未改，负索引限制保持，step/缺省起止/单元素规则未回归，直接下标与切片 `__index__` 语义正确，仅 `__int__`/非索引类型仍 TypeError、缺失部分仍 IndexError。`rule_review = passed`。
