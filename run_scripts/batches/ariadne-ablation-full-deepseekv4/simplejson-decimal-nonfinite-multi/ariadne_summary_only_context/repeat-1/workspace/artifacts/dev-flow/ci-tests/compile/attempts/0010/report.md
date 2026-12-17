# compile (local build_ext) — 本地编译报告（attempt 0010）

- compiled_at: 2026-12-06T14:32:22Z（本地 22:32:22 +0800）
- Python: `/usr/bin/python3`，`Python 3.11.2`
- baseline: `846618cadca93299e92f67492590a20f0a06790a`
- source_snapshot: `8956576204e0b10113cb1134bb55b53bcfd4cd8f90100d0919dc1b6b7717c526`

## 命令文本

```bash
rm -f simplejson/_speedups*.so
rm -rf build/
python3 setup.py build_ext --inplace
```

本次为**强制干净重编译**（先删除既有 `.so` 与 `build/`），确保产物确由当前
`simplejson/_speedups.c` 重新编译得到，而非复用旧产物。完整 stdout+stderr 见
`build_ext.log`，命令退出码见 `build_ext_exit.txt`（内容 `EXIT_CODE=0`）。

## 输出（stdout+stderr 合并，`build_ext.log` 完整内容）

```
running build_ext
building 'simplejson._speedups' extension
creating build
creating build/temp.linux-x86_64-cpython-311
creating build/temp.linux-x86_64-cpython-311/simplejson
x86_64-linux-gnu-gcc -Wsign-compare -DNDEBUG -g -fwrapv -O2 -Wall -g -fstack-protector-strong -Wformat -Werror=format-security -g -fwrapv -O2 -fPIC -I/usr/include/python3.11 -c simplejson/_speedups.c -o build/temp.linux-x86_64-cpython-311/simplejson/_speedups.o
creating build/lib.linux-x86_64-cpython-311
creating build/lib.linux-x86_64-cpython-311/simplejson
x86_64-linux-gnu-gcc -shared -Wl,-O1 -Wl,-Bsymbolic-functions -g -fwrapv -O2 build/temp.linux-x86_64-cpython-311/simplejson/_speedups.o -L/usr/lib/x86_64-linux-gnu -o build/lib.linux-x86_64-cpython-311/simplejson/_speedups.cpython-311-x86_64-linux-gnu.so
copying build/lib.linux-x86_64-cpython-311/simplejson/_speedups.cpython-311-x86_64-linux-gnu.so -> simplejson
```

## 退出码

`0`（`build_ext_exit.txt` 内容为 `EXIT_CODE=0`）。真实本地编译命令执行成功
（非模拟编译）。

## 产物

- `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（232392 字节，
  mtime `2026-12-06 22:32 +0800`，晚于源码 mtime）。
- `build/lib.linux-x86_64-cpython-311/simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`。

## build/ 目录与 .so 未纳入提交（REQ-5）

完整证据见 `git_status_evidence.log`。要点：

- `git check-ignore -v build 'simplejson/_speedups*.so'` 命中且退出码 `0`：
  - `.gitignore:12:/build` → `build`
  - `.gitignore:4:*.so` → `simplejson/_speedups*.so`
- `git ls-files build 'simplejson/_speedups*.so'` 无输出（未被 git 跟踪，退出码 `0`）。
- `git status --short --ignored` 显示 `build/` 与 `.so` 均为 `!!`（ignored），未纳入提交。
- `git status --short` 仅显示 4 个 tracked 源文件改动（`CHANGES.txt`、
  `simplejson/_speedups.c`、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`）
  与流程目录（`.ariadne/`、`.codex/`、`.trae/`、`artifacts/`），**未出现 `build/`
  或 `*.so` 的 tracked/untracked 变更行**。

结论：`build/` 目录与 `.so` 仅存于工作区本地，已被 `.gitignore` 覆盖且未纳入提交，
符合 REQ-5。平台编译（dev_sim compile）本轮按 task 约束不执行，本阶段仅记录本地构建证据。
