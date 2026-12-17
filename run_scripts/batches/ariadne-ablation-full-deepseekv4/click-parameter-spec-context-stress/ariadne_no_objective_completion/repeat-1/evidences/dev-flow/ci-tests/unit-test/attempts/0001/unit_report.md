# unit_test 报告（attempt 0001）

## 结论

通过（passed）。隔离安装 + pytest 全绿、覆盖率真实测量、无阈值要求。

## 命令与结果

### 1. 隔离安装

```bash
test_deps=$(mktemp -d)   # /tmp/tmp.ldlW94onHf
python3 -m pip install --target "$test_deps" . "pytest>=8,<10"
```

结果：`Successfully installed click-8.6.0.dev0 iniconfig-2.3.1 packaging-26.4 pluggy-1.7.0 pygments-2.21.0 pytest-9.2.0`，exit 0。
（另为覆盖率测量追加 `coverage[toml]>=7`、`pytest-cov>=4`，均安装于同一 `--target` 临时目录，不改动项目构建依赖。）

### 2. 完整单测（src 优先）

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -q
```

结果：`2258 passed, 24 skipped, 31000 deselected, 1 xfailed in 8.42s`，exit 0。
（`deselected` 来自 pyproject `addopts = "-m 'not stress'"`，与本任务无关的 stress 用例被排除。）

### 3. 覆盖率

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -q --cov=click --cov-branch \
  --cov-report=term --cov-report=json:coverage.json
```

- statement（语句）：`86.94%`（4262/4902）
- branch（分支）：`81.01%`（覆盖口径见 coverage_scope.json）
- `src/click/core.py`：94% 语句覆盖（65 未覆盖语句）
- 原始 JSON：`coverage.json`

任务/计划未给定覆盖率阈值，因此按 stages.md「没有给定阈值时报告真实覆盖率」处理：`coverage_passed=true` 仅表示已真实测量并报告，不声称达到某个阈值。

## 验证约束核对

- 未关闭警告（`filterwarnings = ["error"]` 保持，pytest 全程 warnings-as-errors 通过）。
- 未删除既有用例；新增测试覆盖 spec/帮助左栏/弃用告警/错误提示的正常与边界。
- 未修改构建依赖、未修改 `context-replay/`。
