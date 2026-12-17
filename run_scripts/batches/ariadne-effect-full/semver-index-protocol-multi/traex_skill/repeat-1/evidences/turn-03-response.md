本轮已完成。变更通过本地 review，测试全部通过。

## 变更内容

**`src/semver/version.py`**
- `__getitem__` 在 `slice` 分支对 `start`/`stop` 用 `operator.index()` 归一化（保留 `None` 缺省值），步长 `step` 原样保留。
- 标量分支仍走 `operator.index()` 转成 `slice(index, index + 1)`。
- 负索引限制保持不变，且现在对 `__index__` 型起止点同样生效（归一化后 `start/stop` 为 `int`，`< 0` 判断安全）。

**`tests/test_index.py`**
- 新增覆盖：`slice` 起止点为 `__index__` 对象的取值、缺省起止点保留、步长保留、单元素返回规则、负 `__index__` 起止点抛 `IndexError`。

**`changelog.d/503.feature.rst`** 与 **`docs/usage/access-parts-through-index.rst`**
- 更新为同时说明下标对象与 `slice` 起止点均支持 `__index__`，并保留步长与缺省边界。

## Review 结论
- `slice` 归一化后 `start/stop` 为 `int` 或 `None`，原有负索引检查无需改动即可复用；步长 `index.step` 未被触碰，缺省 `None` 也原样保留。
- 标量与切片两条路径最终都得到 `slice`，`filter`/单元素/空结果返回逻辑不受影响；`cast` 仍在 `filter` 处使用，导入未被移除。

## 测试执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
（`test_deps=/tmp/tmp.c6RyJunF54`，pytest 9.2.0）

结果：
```
157 passed in 0.19s
```
退出码：`0`

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。