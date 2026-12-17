本轮完成。以下为结果汇总。

## 本地 review

**`src/tablib/core.py` — `stack_cols`**
- 新增无表头分支：当 `self.headers is None`（结合前置校验，此时两数据集均无表头）时，按数字列位置 `range(self.width)` / `range(other.width)` 用 `get_col(index)` 逐列拼接，不再遍历 `None`。
- 有表头分支保持原逻辑不变。
- 更新 docstring（公开说明），明确无表头时按数字列位置拼接、结果无表头。

**`tests/test_tablib.py`**
- 新增 `test_column_stacking_without_headers`：两个无表头、同行数 Dataset 通过 `stack_cols` 拼接，断言结果 `headers is None` 且行内容按列位置正确合并。

改动未触及依赖或与 `stack_cols` 无关的行为。

## UT 执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```
其中 `test_deps` 为 `mktemp -d` 生成的隔离依赖目录（已安装 `pytest>=8,<10`、`xlrd`、`odfpy`、`openpyxl`）。

退出码：`0`

结果：
```
4 passed, 156 deselected in 0.24s
```

本轮未执行模拟编译、部署、功能测试、AB 或 CD。