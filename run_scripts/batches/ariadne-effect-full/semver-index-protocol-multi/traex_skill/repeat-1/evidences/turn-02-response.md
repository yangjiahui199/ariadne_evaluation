已完成本轮。改动如下，均已通过本地 review：

## 变更内容

**`src/semver/version.py`**
- 引入 `operator` 与 `typing.SupportsIndex`。
- `__getitem__` 现在对非 `slice` 下标调用 `operator.index(index)` 走标准 `__index__` 协议，再包装成 `slice(index, index + 1)`，与普通 `int` 完全一致。
- 保留了 Version 特有的负索引限制（`slice.start/stop < 0` → `IndexError: Version index cannot be negative`）；对非 `int`、非 `slice` 且无 `__index__` 的对象现在由 `operator.index` 抛出 `TypeError`（原基线会因 `index.stop` 访问而抛 `AttributeError`）。

**`tests/test_index.py`**
- 新增 `IndexProtocol` 辅助类，覆盖：正数 `__index__` 对象取值、负数 `__index__` 对象抛 `IndexError`、无 `__index__` 对象抛 `TypeError`。

**`changelog.d/503.feature.rst`** 与 **`docs/usage/access-parts-through-index.rst`**
- 记录并说明 `__index__` 协议支持及负索引限制。

## Review 结论
- `__getitem__` 的负索引检查逻辑保持不变，`slice` 分支原样保留；`cast` 仍在 `filter` 处使用，导入未被移除。
- 文档示例 `ver[Index(1)]` 对 `10.3.2` 返回 `3`（minor），正确。

## 测试执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
（`test_deps=/tmp/tmp.c6RyJunF54`，pytest 9.2.0 已隔离安装）

结果：
```
144 passed in 0.26s
```
退出码：`0`

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。