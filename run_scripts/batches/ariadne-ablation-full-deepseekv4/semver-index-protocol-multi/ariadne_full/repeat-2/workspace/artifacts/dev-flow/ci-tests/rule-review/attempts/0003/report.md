# 本地 review：Version 下标与切片支持标准索引协议（__index__）及边界语义

- plan_id：`semver-index-protocol-multi`
- 阶段：`rule_review`
- attempt：`0003`
- review 范围：`.`（工作区根），对照基线 `artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `d447b0e0…`）与当前 review_snapshot `83c5f788…`
- 结论：**passed**（范围合规、依赖未改、负索引限制保持、step/缺省起止/单元素规则未回归、直接下标与切片 `__index__` 语义正确、仅 `__int__`/非索引类型仍 TypeError、缺失部分仍 IndexError）

## 1. 变更范围核验

`git status --porcelain` + `git diff --name-only`：

| 状态 | 文件 | 是否允许 |
| --- | --- | --- |
| modified | `src/semver/version.py` | 是（C-1 生产实现唯一允许文件） |
| modified | `tests/test_index.py` | 是（C-2 测试唯一允许文件） |
| added (untracked) | `changelog.d/503.bugfix.rst` | 是（C-3 changelog bugfix newsfragment） |

框架目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为运行框架/产物，非业务变更。受保护文件核验：`git diff --name-only -- pyproject.toml uv.lock setup.cfg tox.ini .pytest.ini MANIFEST.in src/semver/__init__.py src/semver/_deprecated.py src/semver/_types.py src/semver/cli.py src/semver/_converters.py tests/test_compare.py tests/test_other.py` 输出为空，均**未改动**。依赖与构建配置未改（AC-7.2）。

`src/semver/version.py` 与 `tests/test_index.py` 的 `dev_sim snapshot` 结果与实现阶段记录一致（source_snapshot `f2a7b235…`、test_snapshot `98428dad…`），实现阶段 source/test 快照仍有效。

## 2. 代码行为 review（src/semver/version.py:616-658）

改动：非 slice 下标与 slice 的 start/stop 统一用 `operator.index` 规范化；None 保持缺省；step 原样透传。

- **非 slice 下标**：`index = operator.index(index)` → `slice(index, index+1)`。int 返回自身，`__index__` 对象返回 `obj.__index__()`，行为与同整数下标一致（AC-1.1~1.4）。
- **slice 下标**：start/stop 非 None 时 `operator.index(...)` 规范化为 int，None 保持缺省语义，step 原样透传（`slice(start, stop, index.step)`）。与同整数起止切片结果一致（AC-8.1~8.5）。
- **负索引限制保持不变**：规范化后的负 start/stop（含 `__index__()` 返回负数）进入既有 `index.start < 0 or index.stop < 0` 检查 → 抛 `IndexError("Version index cannot be negative")`（AC-2.1~2.3、AC-10.1~10.3）。负 step 不被该检查拦截，`[5:0:-2]` 等负 step 语义保持（AC-9.1）。
- **单元素与未定义规则保持不变**：`self.to_tuple()[index]` 切片、过滤 None、`len(part)==1` 返回单元素、空则抛 `IndexError("Version part undefined")` 的既有逻辑未改动（AC-9.2、AC-14.1~14.4）。
- **仅 `__int__` 对象与其他非索引类型**：`operator.index` 只接受 int 或实现 `__index__` 的对象，不回退到 `__int__`；对 float/str/None/仅 `__int__` 对象在直接下标或切片 start/stop 位置均抛 `TypeError`（AC-13.1~13.3、AC-8.5、AC-1.4）。

独立行为核验脚本（隔离环境执行，全部断言通过）：正整数 `__index__` 与同整数下标一致；切片 start/stop `__index__` 与同整数切片一致（含 step、None 缺省、单元素、负 step）；负 `__index__`（单下标与切片）抛 `IndexError("Version index cannot be negative")`；负 int/负 slice 仍抛同款 `IndexError`；float/str/仅 `__int__` 对象（单下标与切片 start/stop）抛 `TypeError`；缺失/未定义部分（int、`__index__` 对象、切片全部落在缺失部分）抛 `IndexError("Version part undefined")`。

## 3. 依赖与不相关行为

- 依赖/构建配置未改（见第 1 节）。
- `tests/test_compare.py` 未改，作为回归只读；`tests/test_index.py` 既有用例未删除/弱化（AC-3.4、AC-11.2）。
- `docs/usage/access-parts-through-index.rst` 未改动（该文档以整数/切片/省略描述下标语义，`__index__` 对象经 operator.index 规范化为其返回整数，语义等价，无需更新；结论见 `artifacts/dev-flow/implementations/logs/docs-review.md`）。

## 4. 结论

改动仅落在允许范围（`src/semver/version.py`、`tests/test_index.py`、`changelog.d/503.bugfix.rst`），依赖与不相关行为未改，负索引限制保持，step/缺省起止/单元素规则未回归，直接下标与切片 `__index__` 语义正确，仅 `__int__`/非索引类型仍 TypeError、缺失部分仍 IndexError。`rule_review = passed`。
