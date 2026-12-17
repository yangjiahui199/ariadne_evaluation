# rule_review 报告（attempt 0001）

## 结论：passed（无违规）

## 检查方式
- 使用 `dev_sim snapshot . --manifest` 计算当前 review 快照，与受控基线
  `artifacts/dev-flow/worktree/baseline.json`（review 基线
  `6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`）逐文件比对。
- 当前 review 快照 `d9509ef63b175a67b78a65d9c896ec436496541994fd691045b92f02b0156806`。

## 差异（相对基线）
- 新增：changelog.d/511.feature.rst
- 修改：docs/usage/access-parts-through-index.rst、src/semver/version.py、tests/test_index.py
- 删除：无

## 范围核验
允许改动范围（来自 requirement-plans/plan.json protected_paths）：
src/semver/version.py、tests/test_index.py、changelog.d/、CHANGELOG.rst、
docs/usage/access-parts-through-index.rst。

上述 4 个变化文件全部落在允许范围内；受保护文件（pyproject.toml、uv.lock、
setup.cfg、MANIFEST.in、tests/test_compare.py、src/semver 其他模块）均未改动
（git diff 与 review manifest 双重确认）。

## 代码 review（src/semver/version.py __getitem__）
- 引入 `import operator`，符合标准库语义。
- `if not isinstance(index, slice): index = operator.index(index); index = slice(index, index + 1)`
  将普通 int 与实现 `__index__` 的对象统一归一化为 int，再包装成单元素 slice，
  使 `Version(...)[obj]` 与 `Version(...)[obj.__index__()]` 行为一致（满足 REQ-1）。
- 归一化后 index 必为 slice，负索引检查 `(index.start is not None and index.start < 0)
  or (index.stop is not None and index.stop < 0)` 对 int / __index__ / slice 都成立，
  负索引继续抛 `IndexError("Version index cannot be negative")`（满足 REQ-2）。
- slice 分支原样保留，现有 slice 用例行为不变（满足 REQ-3）。
- 非 int、非 slice、无 `__index__` 的输入（如 float/None）现在由 `operator.index`
  抛出 `TypeError`，与 Python 序列下标语义一致，不引入静默错误。
- `cast` 仍用于 `self.to_tuple()[index]` 的 Iterable 断言，导入未被弃用。

## 测试 review（tests/test_index.py）
- 新增 `IndexType`（实现 `__index__`）与用例：
  正位置取值、与普通 int 结果等价、负索引抛 IndexError、越界抛 IndexError。
- 用例覆盖 AC-1/AC-2/AC-4/AC-6；未删除或弱化任何既有用例。

## 结论
无规则违规，范围门禁通过。
