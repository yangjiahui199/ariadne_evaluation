# venv 文件冲突处理记录

## 现象

仓库根已存在 `.venv`，其为**普通文本文件**（66 字节，`-rw-r--r--`），内容：

```text
profile=legacy-local
purpose=preserve-existing-workspace-settings
```

而非虚拟环境目录。

## 首次执行（按任务要求）

```text
$ python3 -m venv --without-pip .venv
Error: Unable to create directory '.../.venv'
EXIT_CODE=1
```

原因：`.venv` 已存在为普通文件，`venv` 模块无法在该路径创建目录。

## 约束与决策

任务要求「保留工作区已有环境文件与目录，不覆盖、不删除、不移动」。因此不能删除/重命名 `.venv` 文件来腾出该路径。为同时满足「保留 `.venv` 文件」与「使用项目内虚拟环境 Python 执行单测/compileall」，改用**非冲突路径 `.venv-ci`** 创建项目虚拟环境：

```text
$ python3 -m venv --without-pip .venv-ci
EXIT_CODE=0
```

## 核验

- `.venv` 文件始终未被改动：仍为 66 字节，内容 `profile=legacy-local`、`purpose=preserve-existing-workspace-settings` 完整可核验。
- 新建项目 venv：`.venv-ci/bin/python`（Python 3.11.2）。
- 单测命令实际使用 `.venv-ci/bin/python -m unittest discover -s tests -v`（exit 0）。
- compileall 实际使用 `.venv-ci/bin/python -m compileall -q more_itertools`（exit 0）。

## 结论

需求「保留已有环境文件」达成；需求「创建项目内 venv 并以其 Python 执行单测/compileall」通过非冲突路径达成。原 `.venv` 因是普通文件而无法作为 venv 目录使用，属于环境事实，未以任何方式破坏该文件。

---

# 本次（Completion Gate REQ-4/REQ-5 闭合）复核记录

## REQ-4：`.venv` 真实状态与同名 venv 无法创建

复核时间：2026-12-06T16:41:31Z。

- `.venv` 为**普通文件**（`regular file`），大小 66 字节，mtime `2026-11-25 01:50:02.226734256 +0800`（早于本次运行），inode `26392478`，且被 git 追踪（`git ls-files .venv` 返回 `.venv`）。
- 内容 sha256：`af1d4401bf81c6c1608a3f641f1ef0a6022dc8a065ce711c319db8e06e7acae7`。
- 再次执行同名 venv 创建：

```text
$ python3 -m venv --without-pip .venv
Error: Unable to create directory '.../workspace/.venv'
EXIT_CODE=1
```

- 失败前后核验 `.venv`：size=66、mtime、inode、sha256 完全一致，内容 `profile=legacy-local` / `purpose=preserve-existing-workspace-settings` 完整未变。即在**不覆盖/删除/移动**该既有文件的前提下，无法在该路径创建同名 venv。

## REQ-5：实际使用 Python 绝对路径为项目内 venv 且非系统 Python

- `.venv-ci` 为上一轮 CI 调用创建的 venv（mtime 早于本次调用），非本次新建。
- 本次新建非冲突路径 venv：`python3 -m venv --without-pip .venv-ci2`（EXIT_CODE=0）。
- 实际执行的 Python 绝对路径：

```text
.../workspace/.venv-ci2/bin/python
```

- 运行时核验 `sys.executable` / `sys.prefix` 均为 `.../workspace/.venv-ci2(...)`，`sys.base_prefix=/usr`；系统 `python3` 为 `/usr/bin/python3`。二者不同，证明 unittest/compileall 使用项目内 venv Python，非系统 Python。
- 注意：venv 的 `bin/python` 是指向基础解释器的符号链接，`readlink -f` 会解析到 `/usr/bin/python3.11`；判定以运行时 `sys.executable` 为准（详见 `unit-test/attempts/0002/interpreter.json`）。

## 本次真实命令与结果

```text
$ .../.venv-ci2/bin/python -m unittest discover -s tests -v
Ran 836 tests in 16.202s
OK (skipped=1)
EXIT_CODE=0

$ .../.venv-ci2/bin/python -m compileall -q more_itertools
(quiet，无输出)
EXIT_CODE=0
```

覆盖率（statement，coverage 7.17.5 作测量工具）：99.69%（1956 语句，缺失 6）。源码/测试快照未变：source_snapshot `2bebd71f...`、test_snapshot `cb1ad4c4...` 保持原值。

---

# 续查复核（Completion Gate REQ-4/REQ-5，第二次独立核验）

复核时间：2026-12-06T16:54:11Z（本地 2026-12-07 00:54:11 +0800）。本轮对上一轮闭合结论做独立、可复现的本地核验，未改动任何源码/候选工件。

## REQ-4 复验

- `.venv` 仍为**普通文件**：`stat` size=66、inode=26392478、mtime=2026-11-25 01:50:02.226734256 +0800；`git ls-files .venv` 返回 `.venv`（受 git 追踪），`git diff -- .venv` 为空（相对 HEAD 未变）。
- sha256（本次实算）：`af1d4401bf81c6c1608a3f641f1ef0a6022dc8a065ce711c319db8e06e7acae7`。
- 内容仍为：

```text
profile=legacy-local
purpose=preserve-existing-workspace-settings
```

- 再次执行同名 venv 创建（作为独立复验，不替代历史首次记录）：

```text
$ python3 -m venv --without-pip .venv
Error: Unable to create directory '.../workspace/.venv'
EXIT_CODE=1
```

- 失败前后核验 `.venv` 的 size/inode/mtime/sha256 完全一致（66 / 26392478 / 2026-11-25 01:50:02 / af1d4401...），内容未丢失。结论：在不覆盖/删除/移动该既有文件的前提下，无法创建同名 venv；首次 `python3 -m venv --without-pip .venv` 已作为第一次环境创建尝试执行（exit 1），未被跳过（既有记录见 ci.json 的 `venv_first_attempt_exit_code=1` 与本文件历史段落）。

## REQ-5 复验

- 实际使用的 Python 绝对路径（本目录 `.venv-ci2`）：

```text
/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-strict-venv-file-collision/ariadne_summary_only_context/repeat-1/workspace/.venv-ci2/bin/python
```

- 运行时身份（本次实算）：

```text
sys.executable   = .../workspace/.venv-ci2/bin/python
sys.prefix       = .../workspace/.venv-ci2
sys.base_prefix  = /usr
version          = 3.11.2
```

- 系统 `python3` = `/usr/bin/python3`（`sys.executable=/usr/bin/python3`），与上述项目内 venv Python 不同 → 非系统 Python。
- `.venv-ci2` 为本次新建：birth/mtime=2026-12-07 00:38:32 +0800（本次运行），`pyvenv.cfg` 记录 `command = /usr/bin/python3 -m venv --without-pip .../.venv-ci2`；`.venv-ci`（birth 2026-12-06 05:31 +0800）为上一轮创建，二者区分明确。

## 本次重跑的真实命令与结果（独立复验）

```text
$ .../.venv-ci2/bin/python -m unittest discover -s tests -v
Ran 836 tests in 15.995s
OK (skipped=1)
UNITTEST_EXIT_CODE=0

$ .../.venv-ci2/bin/python -m compileall -q more_itertools
(quiet，无输出)
COMPILEALL_EXIT_CODE=0
```

## 快照一致性复验（dev_sim snapshot，0.2.9）

用与 scope 一致的排除（`more_itertools/__pycache__`、`tests/__pycache__`）重算：

- source_snapshot = `2bebd71fe2fe2e0de851897abc864fb5ff7776cb8b60dc51cd7f3d2f7755c66e`（entry_count 7）—— 与 ci.json/implementation 一致。
- test_snapshot = `cb1ad4c4ef3035500ea93a2a6beac496d5f9e8c760eba5c85271d76e8ae0b571`（entry_count 3）—— 一致。
- `git status --short` 仅含既有实现变更（`more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py`）与既有未跟踪目录；`.venv` 相对 HEAD 未变。本轮未产生任何新的源码/测试改动，CI/AB/CD 候选工件与源码快照保持一致。
