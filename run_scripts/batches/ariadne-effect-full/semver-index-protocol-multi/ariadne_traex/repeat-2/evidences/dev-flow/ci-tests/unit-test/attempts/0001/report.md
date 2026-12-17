# Unit Test：支持直接下标的标准索引协议（`__index__`）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- Python：3.11.2
- 时间：2026-11-28T11:15:36Z

## 隔离依赖准备

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- `test_deps` = `/tmp/tmp.3mz4YUhMMg`
- 安装结果：`pytest 9.2.0`（含 `iniconfig`、`packaging`、`pluggy`、`pygments`）
- 退出码：`0`

（pip 打印了系统已装 `byted-gmpt-test-cli` 对 `packaging` 版本范围的依赖冲突警告；该冲突与本次隔离 `--target` 安装无关，且不影响测试执行，`packaging` 已在隔离目录内按 pytest 要求解析为 26.4。）

## 测试命令

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

- `-o addopts=` 清除配置中的 addopts，避免加载未安装的 pytest-cov/doctest 插件。

## 结果

```
........................................................................ [ 51%]
....................................................................     [100%]
140 passed in 0.25s
```

- 退出码：`0`
- 覆盖 `tests/test_index.py`（含新增 `_IndexLike` 三组用例）与 `tests/test_compare.py`，全部通过。
