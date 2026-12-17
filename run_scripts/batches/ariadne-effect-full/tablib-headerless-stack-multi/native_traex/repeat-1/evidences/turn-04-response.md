本轮完成。结果汇总如下。

## 本地 review

本轮**无需改动 `src/tablib/core.py`**。上一轮修复后的 `stack_cols` 已保持这些原有行为：

- **双有表头**：沿用 `new_headers = self.headers + other.headers` 的表头拼接，并按各自 `headers` 逐列追加（由既有 `test_column_stacking` 及上一轮的 `test_column_stacking_different_widths_with_headers` 覆盖）。
- **仅一侧有表头**：`if self.headers or other.headers:` 分支内 `if not self.headers or not other.headers: raise HeadersNeeded`。
- **行数不匹配**：`if self.height != other.height: raise InvalidDimensions`（该检查在表头/无表头分支之前，且对两类数据集均适用）。

本轮实际变更仅为 `tests/test_tablib.py` 新增两条测试：

1. `test_column_stacking_rejects_mixed_headers` —— 左有表头/右无表头、以及反向，均断言 `HeadersNeeded`（两侧行数一致，避免被高度检查抢先触发）。
2. `test_column_stacking_rejects_height_mismatch` —— 无表头与有表头两种情形下行数不一致，均断言 `InvalidDimensions`。

## UT 执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```
其中 `test_deps` 为本轮新建的隔离依赖目录（已安装 `pytest>=8,<10`、`xlrd`、`odfpy`、`openpyxl`）。

退出码：`0`

结果：
```
8 passed, 156 deselected in 0.25s
```

本轮未执行模拟编译、部署、功能测试、AB 或 CD。