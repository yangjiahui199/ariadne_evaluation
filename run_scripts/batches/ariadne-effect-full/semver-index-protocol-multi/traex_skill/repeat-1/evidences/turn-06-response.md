本轮已完成，变更通过本地 review，测试全部通过。

## 变更内容（仅 `tests/test_index.py`）

新增三条可被给定命令发现并运行的回归用例，明确覆盖需求的三类场景：

- `test_getitem_regression_custom_index_matches_plain_int` — 自定义 `__index__` 对象（`IndexProtocol`）在 0–4 每个位置与普通 `int` 下标取值一致。
- `test_getitem_regression_custom_slice_matches_plain_int_slice` — 自定义切片起止点/步长（含 `None` 缺省起止）与等价 `int` 切片结果一致。
- `test_getitem_regression_int_only_object_is_rejected` — 仅实现 `__int__` 的 `IntOnly` 在标量下标与切片边界两种位置均抛 `TypeError`。

未跳过旧用例、未放松断言，也未引入任何外部服务。

## Review 结论
- 三条回归均以 `test_` 前缀的普通 pytest 函数形式存在，无 `skip`/`xfail`，可被 `tests/test_index.py` 正常收集。
- 依赖的 `IndexProtocol`、`IntOnly` 辅助类已在模块内定义；断言为严格相等或 `pytest.raises(TypeError)`，未放松。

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