本轮完成。

## 变更内容

**`src/tablib/core.py` — `stack_cols`**

原代码在 `new_headers` 为 `None`（两个数据集都无表头）时，仍执行 `for column in self.headers`，导致遍历 `None` 抛 `TypeError`。修复后按数字列位置拼接：

- 无表头时：用 `get_col(index)` 按列位置依次 `append_col`，结果 `headers` 保持 `None`；
- 有表头时：保持原有按列名拼接行为不变。

**`tests/test_tablib.py`**

新增 `test_column_stacking_no_headers`，验证两个无表头且同行数的数据集 `stack_cols` 后按列位置拼接、结果无表头。

## 本地 review

- 类型检查、表头一致性检查、高度校验均保持原顺序，未改变原有语义。
- 修复仅影响无表头分支（此前该分支必然报错），有表头路径不变。
- 新测试覆盖了不同列宽（3 列 + 2 列）的无表头拼接与结果无表头断言。

## 测试结果

依赖安装成功（`pytest-9.2.0`、`xlrd`、`odfpy`、`openpyxl` 等，隔离在临时目录；存在一个与系统包 `packaging` 无关的既有冲突告警）。

命令：

```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

结果：

```
4 passed, 156 deselected in 0.29s
```

退出码：`0`