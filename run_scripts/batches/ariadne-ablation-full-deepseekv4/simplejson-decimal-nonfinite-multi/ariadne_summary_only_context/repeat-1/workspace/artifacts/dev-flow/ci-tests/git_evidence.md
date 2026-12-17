# Git 证据：build/ 与 .so 未进入版本控制

- 产物定位：`artifacts/dev-flow/ci-tests/git_evidence.md`
- 原始命令输出：`artifacts/dev-flow/ci-tests/snapshots/git_evidence_raw.log`
- 采集时间（UTC）：`2026-12-07T13:13:25Z`
- 仓库分支：`master`，HEAD = `846618cadca93299e92f67492590a20f0a06790a`（"Benchmark baseline"）

## 1. .gitignore（排除规则来源）

```text
*.egg-info
*.egg
*.pyc
*.so
*.pyd
.DS_Store
/.claude/
/MANIFEST
/.coverage
/coverage.xml
/htmlcov
/build
/dist
/docs
/tsan_report.txt
```

关键行：`*.so`（第 4 行）与 `/build`（第 12 行）分别忽略所有 `.so` 产物与 `build/` 目录。

## 2. 已跟踪文件核对（无 .so / 无 build/）

```text
$ git ls-files | grep -E '\.so$|^build/'
(空 —— 无任何被跟踪的 .so 或 build/ 文件；grep 退出码 1)

$ git ls-files | wc -l
62
```

`git ls-files`（版本控制中的全部 62 个文件）不含任何 `.so` 或 `build/` 文件。

## 3. HEAD 提交内容核对

`git log -1 --name-only` 的 62 个文件不含任何 `.so` 或 `build/` 条目；HEAD 提交仅包含源码、测试与配置（如 `simplejson/_speedups.c`、`simplejson/tests/test_decimal.py` 等），无编译产物。

```text
$ git log -1 --name-only --format='' | grep -E '\.so$|^build/'
(空 —— HEAD 提交不含 .so 或 build/ 文件；grep 退出码 1)
```

## 4. git check-ignore（忽略规则命中）

```text
$ git check-ignore -v build/ simplejson/_speedups.cpython-311-x86_64-linux-gnu.so build/lib.linux-x86_64-cpython-311/simplejson/_speedups.cpython-311-x86_64-linux-gnu.so
.gitignore:12:/build	build/
.gitignore:4:*.so	simplejson/_speedups.cpython-311-x86_64-linux-gnu.so
.gitignore:12:/build	build/lib.linux-x86_64-cpython-311/simplejson/_speedups.cpython-311-x86_64-linux-gnu.so
```

## 5. git status（忽略态，非未跟踪态）

```text
$ git status --porcelain --ignored | grep -E 'build/|\.so'
!! build/
!! simplejson/_speedups.cpython-311-x86_64-linux-gnu.so
```

`!!` 前缀表示“被忽略”（ignored），而非 `??`（未跟踪但未被忽略）；即 `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 是本地编译产物，被 `.gitignore` 排除，不在版本控制中。

## 6. 工作区状态（未跟踪目录不含 build/ 或 .so）

```text
$ git status --porcelain
 M CHANGES.txt
 M simplejson/_speedups.c
 M simplejson/encoder.py
 M simplejson/tests/test_decimal.py
?? .ariadne/
?? .codex/
?? .dev_sim_data/
?? .trae/
?? artifacts/
```

未跟踪项仅为 `.ariadne/`、`.codex/`、`.dev_sim_data/`、`.trae/`、`artifacts/`；`build/` 与 `.so` 均未以 `??` 出现（它们以 `!!` 被忽略）。

## 7. 结论

- `build/` 目录与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（以及 `build/lib.linux-x86_64-cpython-311/simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`）均为本地 `build_ext --inplace` 产生的编译产物。
- 它们被 `.gitignore` 的 `/build` 与 `*.so` 规则忽略，`git ls-files` 与 HEAD 提交均不含它们，`git status` 以 `!!`（ignored）呈现。
- 结论：**构建目录与 `.so` 未进入版本控制**。
