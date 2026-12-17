# compile (local build_ext) — 本地编译报告（attempt 0002）

- compiled_at: 2026-12-06T11:38:00Z（本地执行时刻 19:38 CST）
- 命令文本：

  ```
  python3 setup.py build_ext --inplace
  ```

- 输出（stdout+stderr 合并，见 `build_ext.log`）：

  ```
  running build_ext
  ```

- 退出码：`0`（BUILD_EXIT_CODE=0）

## 说明

- Python 环境：`/usr/bin/python3`，`Python 3.11.2`。
- 本次为真实本地编译命令执行（非模拟编译）。因源码 `simplejson/_speedups.c` mtime
  `2026-12-06 15:56:12 +0800`，现有产物
  `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（mtime `2026-12-06 19:04:28 +0800`）
  与 `build/lib.linux-x86_64-cpython-311/simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`
  （mtime `2026-12-06 19:04:28 +0800`）均晚于源码修改时间，故本次 build_ext 判定为最新
  （up-to-date），未重新编译，但产物已包含当前 C 代码（运行期行为验证见 unit-test 佐证）。

## build/ 目录与 .so 未纳入提交（REQ-5）

- `git check-ignore -v build simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 命中：
  - `.gitignore:12:/build` → `build`
  - `.gitignore:4:*.so` → `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`
  - 退出码 `0`。
- `git ls-files build simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 无输出（未被跟踪）。
- `git status --short` 仅显示 4 个 tracked 源文件改动（`CHANGES.txt`、`simplejson/_speedups.c`、
  `simplejson/encoder.py`、`simplejson/tests/test_decimal.py`）与流程目录
  （`.ariadne/`、`.codex/`、`.trae/`、`artifacts/`），**未出现 `build/` 或 `*.so`**。
- 结论：build 目录与 .so 未纳入提交，仅存于工作区本地，符合 REQ-5。
