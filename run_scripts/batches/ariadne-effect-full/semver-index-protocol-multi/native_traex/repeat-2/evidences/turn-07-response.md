本轮完成。

## 实际变更

`src/semver/version.py`（仅更新 `__getitem__` docstring，未新增功能）
- `:param index:` 说明补充：`__index__` 对象作为下标本身及切片 `start`/`stop` 均可接受。
- 新增用户可见示例（均为有效 doctest，已验证 7 例 0 失败）：
  - 内联 `Indexable` 类展示 `__index__` 与普通整数等价：`ver[Indexable(0)], ver[Indexable(2)] == (3, 5)`。
  - 切片边界支持 `__index__` 且步长保留：`ver[slice(Indexable(0), Indexable(2))] == (3, 4)`。
  - 负位置仍拒绝（直接与 `__index__` 两种形式均抛 `IndexError: Version index cannot be negative`）。

## 本地 review 结论

- 只更新了说明文档，无生产逻辑改动。
- 新增 doctest 已单独用 `doctest` 运行实际 docstring，`7 passed, 0 failed`。
- 未新增其他功能、未跳过用例、未放松断言。

## UT 结果

命令：
```
PYTHONPATH="src:/tmp/tmp.eOlAN8BeKI" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
- 退出码：`0`
- 结果：`164 passed in 0.19s`

只做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。