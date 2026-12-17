# unit_test — 本地验证命令与覆盖率

- 源码快照：`05ddf9f1ea42cebe99bd2edca1f06a1d31c90ab725806d6e5f972cd30d6dc5b1`
- 测试快照：`18e404819ed325fb270281eec9f296b20bb1837065b1cb07a11cd1b4b95a17f3`
- 快照生成时间：2026-12-04T08:51:30Z
- 测试依赖临时目录：`/tmp/tmp.h36gojSrj4`（见 `test_deps.path`）

## 命令与结果（真实执行）

### (a) 准备测试依赖

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- 退出码：0
- 安装版本：`pytest-9.2.0`（满足 `>=8,<10`），附带 `iniconfig-2.3.1`、`packaging-26.4`、`pluggy-1.7.0`、`pygments-2.21.0`。
- pip 对全局包 `byted-gmpt-test-cli` 的 `packaging<26` 冲突提示来自 `--target` 隔离安装，不影响临时目录内 pytest 运行。

### (b) 单元测试

```bash
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py
```

- 退出码：0
- 结果：`17 passed in 0.13s`

### (c) 本地编译检查

```bash
python3 -m compileall -q boltons
```

- 退出码：0

### (d) 功能回归

```bash
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py
```

- 退出码：0
- 结果：`22 passed in 0.12s`

## 覆盖率（真实测量）

- scope：`boltons.fileutils`（本次变更模块），branch=True（沿用 `tests/.coveragerc`）
- 测量命令：`PYTHONPATH="$test_deps" python3 -m coverage run --branch --source boltons.fileutils -m pytest -q tests/test_fileutils.py`

| 口径 | 值 |
| --- | --- |
| statement | 59.38% |
| line | 59.38% |
| branch | 43.55% |

原始报告见 `coverage.json`；scope 定义见 `coverage-scope.json`。task/plan 未给定覆盖率阈值，
按 stages.md 约定报告真实覆盖率，不声称达到某一阈值；`coverage_passed=true` 表示已按既定口径
完成真实测量且无阈值可违反。

## 结论

四条本地命令全部退出码 0，新增回归用例覆盖满窗口、keep=1 多次轮转、稀疏备份、扩展名/无扩展名、
keep=0 不变等正常与边界行为，真实覆盖率已记录。unit_test 通过。
