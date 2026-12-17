# 覆盖率口径

- scope：`src/platformdirs`（源码包，与 worktree scope 的 source 一致）
- 测量命令：`python3 -m coverage run --rcfile .coveragerc -m pytest -q tests/test_unix.py`（branch=true）
- 实测（TOTAL，1569 语句 / 236 分支）：
  - statement coverage：60.74%
  - line coverage：60.74%
  - branch coverage：51.27%
- 改动文件 `src/platformdirs/unix.py`：99%（236 语句，1 miss @ line 422）
- 阈值：任务/计划未规定覆盖率阈值；按 stages.md 约定报告真实覆盖率，不编造达标口径。
- 说明：整体覆盖率受 `test_unix.py` 不加载 windows/macos/android/ios/__main__/testing 等模块影响；本轮 unit_test 仅按要求运行 `tests/test_unix.py`。
