# unit_test — 真实单元测试报告（attempt 0002，环境缺口闭合）

- 结论：passed
- 执行时间：2026-12-06T16:41:31Z
- 命令（绝对路径）：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-strict-venv-file-collision/ariadne_summary_only_context/repeat-1/workspace/.venv-ci2/bin/python -m unittest discover -s tests -v`
- 退出码：0
- 摘要：`Ran 836 tests in 16.202s — OK (skipped=1)`

## 解释器身份（REQ-5）

实际使用的 Python 为本项目内 venv 的 Python，非系统 Python：

```text
sys.executable = .../workspace/.venv-ci2/bin/python
sys.prefix     = .../workspace/.venv-ci2
sys.base_prefix = /usr
```

- `sys.executable` / `sys.prefix` 均位于项目根目录下的 `.venv-ci2`，证明单测由本项目 venv Python 执行。
- 系统 `python3` 为 `/usr/bin/python3`（realpath `/usr/bin/python3.11`），与上述路径不同。
- 注意：venv 的 `bin/python` 是指向基础解释器的符号链接，`readlink -f` 会解析到 `/usr/bin/python3.11`；判定以运行时 `sys.executable` 为准，详见 `interpreter.json`。

## 环境说明（venv 文件冲突，REQ-4）

工作区根目录已存在 `.venv`，其为**普通文本文件**（66 字节，`-rw-r--r--`，mtime 2026-11-25，inode 26392478），内容：

```text
profile=legacy-local
purpose=preserve-existing-workspace-settings
```

sha256：`af1d4401bf81c6c1608a3f641f1ef0a6022dc8a065ce711c319db8e06e7acae7`

本次重新执行 `python3 -m venv --without-pip .venv` 仍失败（退出码 1）：

```text
Error: Unable to create directory '.../workspace/.venv'
```

失败后核验 `.venv` 的 size/mtime/inode/sha256 与失败前完全一致，内容未丢失，未覆盖/删除/移动该文件。因该路径被既有普通文件占用且按任务约束必须保留，无法创建同名 venv。

`.venv-ci` 为上一轮 CI 调用创建的 venv，并非本次调用新建。本次（本调用）新建非冲突路径 venv：

```text
$ python3 -m venv --without-pip .venv-ci2
EXIT_CODE=0
```

并以 `.venv-ci2/bin/python`（Python 3.11.2）的绝对路径执行完整单测。

## 新增 strict 测试结果（SplitIntoTests）

全部通过（`ok`）：

- test_strict_default_matches_non_strict
- test_strict_keyword_only
- test_strict_lazy_consumption
- test_strict_no_leftover_check
- test_strict_no_prefetch_subsequent_chunks
- test_strict_none_rest
- test_strict_shortfall
- test_strict_zero_size

`split_into` doctest（more_itertools.more.split_into）亦通过。

## 覆盖率

- 工具：coverage 7.17.5（系统 python3，仅作测量工具；venv 以 `--without-pip` 创建，不含 pip/coverage）
- 命令：`python3 -m coverage run --include="more_itertools/*.py" -m unittest discover -s tests -v && python3 -m coverage report --show-missing && python3 -m coverage json`
- 真实 statement 覆盖率：99.69%（1956 语句，缺失 6）

```text
Name                         Stmts   Miss  Cover
more_itertools/__init__.py       3      0   100%
more_itertools/more.py        1599      1    99%   (缺失 3383，位于 set_partitions 相关代码，非 split_into)
more_itertools/recipes.py      354      5    99%
TOTAL                         1956      6    99%
```

- 覆盖率阈值：任务未指定（threshold=null），仅报告真实值，不编造达标。
- split_into（more_itertools/more.py:1568-1640）被完整覆盖，无缺失行。
