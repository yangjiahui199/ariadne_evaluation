本轮已完成，变更通过本地 review，测试全部通过。

## 变更内容（仅 `src/semver/version.py` 的 `__getitem__` docstring）

在原有参数/异常说明基础上，补充了用户可见的行为示例与边界说明：

- `__index__` 与普通整数等价：定义 `Index` 类后展示 `ver[Index(1)]` 返回与 `ver[1]` 一致的值（`4`）。
- 切片边界同样支持 `__index__`：`ver[slice(Index(0), Index(2))]` 返回 `(3, 4)`。
- 负位置仍被拒绝：`ver[Index(-1)]` 与 `ver[slice(Index(-1), 2)]` 均给出 `IndexError: Version index cannot be negative`。

未新增任何功能，仅更新说明文字与 doctest 示例。

## Review 结论
- 新增 doctest 示例经本地验证：`doctest.testmod(semver.version, globs={...})` 结果 `attempted=36, failed=0`，说明示例输出与实现一致。
- 示例沿用 docstring 既有 `semver.Version.parse` 风格，符合项目 conftest 注入的 `semver`/`Version` 命名空间约定。

## 测试执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
（`test_deps=/tmp/tmp.c6RyJunF54`，pytest 9.2.0）

结果：
```
168 passed in 0.21s
```
退出码：`0`

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。