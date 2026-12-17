本轮完成。

## 实际变更

`tests/test_index.py`
- 新增 `test_getitem_index_protocol_regression`，作为本需求的显式自动化回归，覆盖三类输入：
  - 自定义索引：`version_info[Indexable(1)] == version_info[1] == 2`（`__index__` 与等价 int 一致）。
  - 切片：`slice(Indexable(0), Indexable(3))` 与 `slice(Indexable(0), Indexable(5), 2)`，起止实现 `__index__` 且步长保留。
  - 仅实现 `__int__` 的错误输入：`OnlyInt` 作直接下标和切片起点均抛 `TypeError`。

未跳过旧用例、未放松断言、未使用外部服务；旧用例全部保留。

## 本地 review 结论

- 回归测试位于 `tests/test_index.py`，函数名为 `test_*`，可被给定命令正常收集并运行。
- 三方面断言分别对应自定义索引、切片、`__int__` 错误输入，无跳过与弱化。
- 生产代码未改动（沿用 `operator.index` 实现）。

## UT 结果

命令：
```
PYTHONPATH="src:/tmp/tmp.P2UZZMWcIc" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
- 退出码：`0`
- 结果：`164 passed in 0.20s`

只做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。