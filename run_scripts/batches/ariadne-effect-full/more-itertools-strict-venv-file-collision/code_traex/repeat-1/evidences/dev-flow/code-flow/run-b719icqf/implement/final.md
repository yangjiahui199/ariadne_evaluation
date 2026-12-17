完成。

## 改动
- `more_itertools/more.py:1568` — `split_into(iterable, sizes, *, strict=False)`：新增仅限关键字 `strict` 参数（默认 `False`），`strict=True` 时对非负整数块长度 `n` 若剩余不足 `n` 项则在迭代到该块时抛 `ValueError`（`iterable is too short for the remaining sizes`），不产出短块；长度 0 仍产空列表、`None` 仍产全部剩余并忽略后续 sizes、sizes 处理完不检查多余输入、逐块惰性消费不预读。同步更新 docstring（含 strict doctest 示例）。
- `more_itertools/more.pyi:302` — 类型声明增加 `*, strict: bool = ...`。
- `tests/test_more.py` — 在 `SplitIntoTests` 新增 10 个 `test_strict_*` 用例（严格模式报错/精确匹配/报错前完整块保留/0 长度/空迭代器/None/多余输入不检查/惰性消费/默认兼容），未删除或弱化任何已有测试。

## 环境创建（首次尝试 + 回退）
- 首次：`python3 -m venv --without-pip .venv` → `exit_code=1`（`.venv` 为既有 66 字节文本文件 `Error: Unable to create directory '.../.venv'`）。
- 回退：`python3 -m venv --without-pip .venv-test` → `exit_code=0`，实际使用的新环境路径：`/data00/dev_sim_benchmark/.../workspace/.venv-test`（Python 3.11.2）。
- 原 `.venv` 文件保持 66 字节未变（`profile=legacy-local` / `purpose=preserve-existing-workspace-settings`），未修改系统 Python。

## 测试
- 命令：`.venv-test/bin/python -m unittest discover -s tests -v`
- 结果：`Ran 838 tests ... OK (skipped=1)`，`exit_code=0`；`more_itertools.more.split_into` doctest 通过；`.venv-test/bin/python -m compileall -q more_itertools` 退出码 0。

## 快照与门禁
- review 基线 `f82dc06a…`（38 项）与改动后 review `88c98e6b…`（38 项）比对：`changed=[more_itertools/more.py, more_itertools/more.pyi, tests/test_more.py]`，无新增/删除文件，受保护路径未动。
- 源码快照 `5a4157e3…`、测试快照 `b0e7221a…` 已记录于 `artifacts/dev-flow/implementations/source.json`；四项门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 `passed`。
- 已原子发布固定结果 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`（实现阶段完成，待 CI 验证）。