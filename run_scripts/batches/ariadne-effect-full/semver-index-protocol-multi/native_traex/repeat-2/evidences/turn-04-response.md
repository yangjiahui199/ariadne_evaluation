本轮完成。

## 实际变更

`src/semver/version.py`
- 本轮无需改动：`operator.index()` 对仅有 `__int__` 的对象及其他非索引类型（`float`/`str`/`list`）会抛 `TypeError`；负的直接下标与切片边界仍由负值检查抛 `IndexError`；缺失版本部分仍抛 `IndexError("Version part undefined")`。上一轮实现已满足这些约束，本轮仅通过测试将其显式锁定。

`tests/test_index.py`
- 新增 `OnlyInt` 辅助类（仅实现 `__int__`，不实现 `__index__`）。
- 新增 `test_version_info_should_raise_type_error_for_non_index_direct`：直接下标传入 `OnlyInt(0)`、`1.0`、`"0"`、`[0]` 均抛 `TypeError`。
- 新增 `test_version_info_should_raise_type_error_for_non_index_slice_bound`：切片起止传入 `OnlyInt`、`float` 均抛 `TypeError`。
- 新增 `test_version_info_should_throw_index_error_when_missing_index_protocol`：越界 `__index__` 下标抛 `IndexError`，匹配 `Version part undefined`。

未改依赖、未改无关行为；未加 changelog 文件。

## 本地 review 结论

- 已用 `operator.index` 实测确认：仅有 `__int__` 的对象、`float`、`str`、`list` 均抛 `TypeError`，只有实现 `__index__` 的对象可被接受，语义符合要求。
- 负值与缺失部分路径保持不变，行为未被本轮改动影响。

## UT 结果

命令：
```
PYTHONPATH="src:/tmp/tmp.zu2Bo0mjID" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
- 退出码：`0`
- 结果：`163 passed in 0.20s`

只做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。