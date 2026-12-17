完成。

## 实现结果

**代码改动**（仅 3 个文件，范围符合约束）：
- `more_itertools/more.py:1568` — `split_into(iterable, sizes, *, strict=False)`：新增仅限关键字 `strict` 参数；`strict=True` 时对非负整数块在 `islice` 消费后检查 `len(chunk) < size` 则抛 `ValueError`，不产出该不足块；`0` 仍产出 `[]`、`None` 仍产出全部剩余并 `return`、sizes 耗尽后不检查多余输入、逐块惰性消费；docstring 补充 strict 语义与 3 个 doctest 示例。
- `more_itertools/more.pyi:302` — 类型声明更新为 `def split_into(iterable: Iterable[_T], sizes: Iterable[int | None], *, strict: bool = ...) -> Iterator[list[_T]]: ...`
- `tests/test_more.py:1704` — 新增 8 个回归测试（keyword-only、不足抛 ValueError 且保留已产出块、空 iterable、0 块、None 语义、多余输入不报错、惰性、默认兼容），保留全部既有测试。

**环境创建与测试**：
- 第一次尝试 `python3 -m venv --without-pip .venv`：`exit=1`，报错 `Error: Unable to create directory '.../.venv'`（`.venv` 是受保护的 tracked 文件，非目录），`.venv` 文件内容与 sha256 均未变（`af1d4401...`）。
- 新建项目内环境：`.venv-run`（`python3 -m venv --without-pip .venv-run`，Python 3.11.2），未覆盖/删除/移动既有 `.venv`，未改系统 Python（`/usr/bin/python3` sha 不变）。
- 测试命令：`.venv-run/bin/python3 -m unittest discover -s tests -v` → **`Ran 836 tests ... OK (skipped=1)`，exit=0**。
- `compileall`：`.venv-run/bin/python3 -m compileall -q more_itertools` → exit=0（本地诊断）。
- doctest：`more_itertools.more` 550 attempted / 0 failed。

**快照与门禁**：review 基线 `2d51e6b1...`（102 项）；改后 source/test/review 快照分别 `6ab0da45...`/`149c0b67...`/`e1efcbdd...`。review manifest 与基线对比仅 3 个目标文件变更、无增删，`.venv` 与受保护路径未变。四项实现门禁全部 `passed`。

**固定结果已落盘**：`artifacts/dev-flow/implementations/result.json` = `{"conclusion": "succeeded"}`（CI/AB/CD 待后续阶段）。