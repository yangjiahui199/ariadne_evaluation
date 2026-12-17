# unit_test 报告（attempt 0001）

## 结论
passed：`tests/test_unix.py` 全量通过，退出码 0。

## 命令与结果
- 命令：`PYTHONPATH=src:<mktemp-deps> python3 -m pytest -q tests/test_unix.py`
- 结果：`874 passed`，exit code 0（见 `pytest-unix.log`）

## 覆盖率（真实测量，scope=src/platformdirs）
- 语句覆盖率：60.79%（955/1571）
- 分支覆盖率：51.27%（121/236）
- 变更文件 `unix.py`：语句 99.58%、分支 97.73%

> task/plan 未指定覆盖率阈值，本报告仅记录真实测量值，未编造“达标”结论。
> 覆盖率为全业务根 `src/platformdirs`（含 Linux 单测未导入的 windows/macos/ios/android 后端），因此整体数值偏低属预期。

## 依赖与元数据
- 测试依赖：mktemp 目录安装 `pytest>=9,<10`（9.2.0）与 `pytest-mock`（3.17.0）
- `src/platformdirs/version.py` 已存在（本地生成，被 `.gitignore` 排除，不纳入交付）

## 证据
- 原始 pytest 输出：`pytest-unix.log`
- 覆盖率 JSON：`coverage.json`
- 覆盖率口径：`coverage-scope.json`
