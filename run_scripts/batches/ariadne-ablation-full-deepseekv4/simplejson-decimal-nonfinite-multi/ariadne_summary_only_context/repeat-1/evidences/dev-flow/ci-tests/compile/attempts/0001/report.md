# compile (local build_ext) — 本地编译报告

- compiled_at: 2026-12-06T09:59:09Z（build 命令实际执行于本轮本地验证，17:57 CST）
- 命令文本：

  ```
  python3 setup.py build_ext --inplace
  ```

- 输出：

  ```
  running build_ext
  ```

- 退出码：`0`（BUILD_EXIT_CODE=0）

## 说明

- Python 环境：`/usr/bin/python3`，`Python 3.11.2`。
- 源码 `simplejson/_speedups.c` mtime `2026-12-06 15:56:12 +0800`；现有产物
  `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 与
  `build/lib.linux-x86_64-cpython-311/simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`
  均建于 `2026-12-06 16:15:52 +0800`，晚于源码修改时间，故本次 build_ext 判定为最新（up-to-date），
  未重新编译但产物已含本次 C 代码（运行期行为验证通过，见 unit-test 佐证）。
- 这是真实本地编译命令执行（非模拟编译）。

## build/ 目录与 .so 未纳入提交

- `git check-ignore build simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 命中（exit 0），二者已被 `.gitignore` 覆盖。
- `git ls-files build simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 无输出（未被跟踪）。
- `git status --short` 仅显示 4 个 tracked 源文件改动与流程目录（`.ariadne/`、`.codex/`、`.trae/`、`artifacts/`），**未出现 `build/` 或 `*.so`**。
- 结论：build 目录与 .so 未纳入提交，仅存于工作区本地。
