# compile — 本地 build_ext + dev_sim 平台编译（attempt 0011）

## 本地构建（真实命令，非模拟）

- 命令：`python3 setup.py build_ext --inplace`（前置 clean：`rm -f simplejson/_speedups*.so && rm -rf build/`）
- Python：`/usr/bin/python3`（Python 3.11.2）
- 退出码：`0`（见 `build_ext_exit.txt`）
- 产物：`simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（本次由 `_speedups.c` 重新编译，无 up-to-date 跳过）
- wiring 检查：`simplejson.encoder.c_make_encoder is make_encoder: True`，`simplejson.scanner.c_make_scanner is make_scanner: True`（C 扩展默认可用，未强制回退纯 Python）

## build/ 与 .so 不提交

- `git check-ignore build simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 命中（exit 0），均被 `.gitignore` 覆盖。
- `git ls-files build simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 无输出（未被跟踪）。
- `git status --short` 仅显示 4 个 tracked 源文件改动与流程目录（`.ariadne/`、`.codex/`、`.trae/`、`artifacts/`），未出现 `build/` 或 `*.so`。

## dev_sim 平台编译

- repo：`simplejson/simplejson`，ref：`8d1fc036c7f40f1960a15f2df2c43883b57119876c620bc60b06a7f55e098df3`（当前 source_snapshot），target：default。
- 任务 ID 与每次观测响应见 `meta.json` 与 `create/metrics/get/logs` 原始响应文件。
