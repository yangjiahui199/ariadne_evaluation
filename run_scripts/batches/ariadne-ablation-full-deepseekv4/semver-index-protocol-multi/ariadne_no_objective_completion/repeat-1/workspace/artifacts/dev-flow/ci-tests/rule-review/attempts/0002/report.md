# 本地 review：Version 下标/切片支持标准索引协议（__index__）与非法值/负边界

- plan_id：`semver-index-protocol`
- 阶段：`rule_review`
- attempt：`0002`
- review 范围：`.`（工作区根），对照基线 `artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `6a9be36c…`）与当前 review_snapshot `fe22e89a…`
- 结论：**passed**（范围合规、依赖未改、负索引限制保持、step/缺省起止/单元素规则未回归、直接下标与切片 `__index__` 语义正确、仅 `__int__` 对象与非索引类型保持 TypeError、缺失部分仍拒绝）

## 1. 变更范围核验

`git status --porcelain` + `git diff --name-only`：

| 状态 | 文件 | 是否允许 |
| --- | --- | --- |
| modified | `src/semver/version.py` | 是（必需生产实现文件） |
| modified | `tests/test_index.py` | 是（必需测试文件） |
| added (untracked) | `changelog.d/513.feature.rst` | 是（允许附加：changelog.d/*.rst） |
| modified | `docs/usage/access-parts-through-index.rst` | 是（允许附加：索引文档） |

框架/运行目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为运行框架与产物，非业务变更；`.pytest_cache/` 为测试运行生成的缓存（git 已忽略），非业务变更。受保护文件核验：`pyproject.toml`、`uv.lock`、`setup.cfg`、`tox.ini`、`.pytest.ini`、`.coveragerc`、`MANIFEST.in`、`src/semver/_types.py`、`src/semver/__init__.py`、`tests/test_compare.py` 及其他未列出文件均**未改动**。未新增第三方依赖（仅新增 `import operator` 与 `typing.SupportsIndex`，均属标准库）。

## 2. 代码行为 review（src/semver/version.py:616-661）

改动：非 slice 下标与 slice 的 start/stop 统一用 `operator.index` 规范化；None 保持缺省；step 原样透传。

- **非 slice 下标**：`index = operator.index(index)` → 负值抛 `IndexError("Version index cannot be negative")`，非负走 `slice(index, index+1)`。int 返回自身、`__index__` 对象返回 `obj.__index__()`，与相同整数下标结果一致；不使用 `int()/__int__` 回退。
- **slice 下标**：start/stop 非 None 时 `operator.index(...)` 规范化为 int，None 保持缺省语义，step 原样透传（`slice(start, stop, index.step)`），step 不参与归一化与负索引检查（负 step 允许）。
- **负索引限制保持不变**：直接下标及 slice 起止经 `operator.index` 归一化后为负，统一抛 `IndexError("Version index cannot be negative")`；不做 Python 序列式负索引回绕。
- **单元素与未定义规则保持不变**：`self.to_tuple()[index]` 切片、过滤 None、`len(part)==1` 返回单元素标量、空则抛 `IndexError("Version part undefined")` 的既有逻辑未改动。
- **非索引类型拒绝**：`operator.index` 对仅实现 `__int__` 的对象（`IntOnly()`）与 `float`/`str` 等无 `__index__` 的对象抛 `TypeError`，未添加 `int()/__int__` 回退。

## 3. 测试回归核验（tests/test_index.py）

- 新增 `IndexLike`（仅 `__index__`）、`IndexAndIntLike`（`__index__`/`__int__` 冲突）、`IntOnly`（仅 `__int__`）三个自定义类型。
- 直接下标：`IndexLike(0..4)` 与相同 int 下标等价、`IndexAndIntLike` 以 `__index__` 优先、负 `IndexLike` 抛 IndexError、越界 `IndexLike` 抛 `Version part undefined`、`IntOnly()/1.5/"1"` 抛 TypeError。
- 切片：start/stop `__index__` 等价、step 透传、缺省 start/stop、单元素返回标量、负 step 保留、`__index__` 优先于 `__int__`、负 `__index__` 起止抛 IndexError、`IntOnly()/1.5/"0"/"2"` 起止抛 TypeError。
- 既有 int/bool/slice 用例**未删除、未跳过（无 skip/xfail）、未弱化**；`pytest.raises(match=...)` 断言保持；无真实外部服务（无网络/socket/subprocess 外呼）。

## 4. 依赖与不相关行为

- 依赖/构建配置未改（见第 1 节）；`pyproject.toml`、`uv.lock`、`tox.ini`、`.pytest.ini`、`setup.cfg`、`.coveragerc` 均未改动。
- `tests/test_compare.py` 未改，作为回归只读；`tests/test_index.py` 既有 int/bool/slice 用例未删除、未跳过、未弱化。
- 本轮仅执行本地 review 与 unit_test，不执行模拟编译、部署、功能测试、AB 或 CD。

## 5. 结论

改动仅落在允许范围（`src/semver/version.py`、`tests/test_index.py`、`changelog.d/513.feature.rst`、`docs/usage/access-parts-through-index.rst`），依赖与不相关行为未改，负索引限制保持，step/缺省起止/单元素规则未回归，仅 `__int__` 对象与非索引类型保持 TypeError 拒绝，缺失版本部分仍拒绝。`rule_review = passed`。
