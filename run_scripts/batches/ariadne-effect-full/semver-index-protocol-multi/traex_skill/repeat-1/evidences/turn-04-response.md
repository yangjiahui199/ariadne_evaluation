本轮已完成，变更通过本地 review，测试全部通过。

## 变更内容

**`src/semver/version.py`**
- 负位置边界判断改为显式括号形式，并去掉此时已冗余的 `isinstance(index, slice)`，使「直接负索引 / 负切片边界 → IndexError」的边界更明确。
- docstring 新增 `:raises TypeError:` 契约：无法经 `__index__` 转成整数的对象抛 `TypeError`。实现本身继续用 `operator.index`（只认 `__index__`，不降级到 `__int__`）。

**`tests/test_index.py`**
- 新增 `IntOnly`（仅 `__int__`）、`IntAndIndex`（同时有 `__int__` 与 `__index__`）辅助类。
- 新增用例锁定边界：
  - 仅 `__int__` 的标量下标 → `TypeError`；
  - 仅 `__int__` 的切片边界 → `TypeError`；
  - `__index__` 优先于 `__int__`（`__index__` 返回 1 取到 minor=2）；
  - `__index__` 标量越界 → `IndexError: Version part undefined`；
  - `__index__` 切片边界越界 → `IndexError: Version part undefined`。
- 原有的负 `__index__` 标量/切片边界 `IndexError`、非索引类型 `TypeError` 用例保持不变。

**`changelog.d/503.feature.rst`** 与 **`docs/usage/access-parts-through-index.rst`**
- 明确仅 `__int__`（无 `__index__`）不可作下标、负索引与缺失版本部分仍抛 `IndexError`。

## Review 结论
- `operator.index` 只接受 `__index__` 协议，`IntOnly` 自然抛 `TypeError`，无需额外分支；`IntAndIndex` 验证了 `__index__` 优先级。
- 负边界检查在 `index` 恒为 `slice` 的前提下等价于 `(start<0) or (stop<0)`，逻辑不变、表达更清晰；步长与缺省边界仍原样保留。

## 测试执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
（`test_deps=/tmp/tmp.c6RyJunF54`，pytest 9.2.0）

结果：
```
165 passed in 0.22s
```
退出码：`0`

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。