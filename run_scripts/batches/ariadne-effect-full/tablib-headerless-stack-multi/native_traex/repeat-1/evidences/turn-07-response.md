本轮完成。结果汇总如下。

## 本地 review

本轮仅更新 `src/tablib/core.py` 中 `stack_cols` 的公开 docstring（未新增功能），补充了：

- **双无表头**：按数字列位置（列索引）拼接，结果无表头。
- **混用报错**：一侧有表头、另一侧无表头时抛出 `HeadersNeeded`。
- **行数约束**：两侧行数（height）不一致时抛出 `InvalidDimensions`。
- **输入不可变**：源数据集不被修改。
- **兼容例子**：给出两个无表头 Dataset 拼接的示例，并注释说明 `stacked.headers is None` 及 `stacked[0] == ('John', 'Adams', 90, 67)`。

`stack_cols` 方法体逻辑本轮无改动（仍为前几轮修复后的实现）。

## UT 执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```
其中 `test_deps` 为本轮新建的隔离依赖目录（已安装 `pytest>=8,<10`、`xlrd`、`odfpy`、`openpyxl`）。

退出码：`0`

结果：
```
9 passed, 156 deselected in 0.23s
```

本轮未执行模拟编译、部署、功能测试、AB 或 CD。