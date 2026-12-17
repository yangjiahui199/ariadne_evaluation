# rule_review 报告（attempt 0001）

- 基线（review）：`8990adb0333b0b44095a662a99ea313d81cda73d723ea79bf9435b44d11397c8`
- 当前（review）：`d13d1d7222dd69cd6b681908e7c55def23dc309bde644a0e0a8645edeb250718`
- 结论：**passed**（真实差异检查无违规）

## 变更范围规则

允许目录/文件：

- 生产实现仅 `src/click/core.py`
- 文档仅 `CHANGES.md`、`docs/parameters.md`、`docs/upgrade-guides.md`
- 测试仅 `tests/test_arguments.py`、`tests/test_options.py`、`tests/test_deprecations.py`

禁止文件：`pyproject.toml`、`uv.lock`、`context-replay/**`

## 差异结果（相对基线 manifest）

- changed（内容变化，7 个）：
  - `CHANGES.md`
  - `docs/parameters.md`
  - `docs/upgrade-guides.md`
  - `src/click/core.py`
  - `tests/test_arguments.py`
  - `tests/test_deprecations.py`
  - `tests/test_options.py`
- added：无
- removed：无
- 违规：无

## 核验

- `git diff --name-only` 与 review manifest 差异一致，仅上述 7 个文件。
- `pyproject.toml`、`uv.lock` 的 sha256 与基线一致（未改动）。
- `context-replay/` 全部 79 个条目 sha256 与基线一致（只读未动）。
- 生产源码中仅 `src/click/core.py` 发生变化，其他 `src/click/*` 未变。
- `src/click/core.py` 内 `human_readable_name` 仅作为弃用兼容属性与 `__init_subclass__` 迁移警告存在，无其他内部引用（`get_error_hint`、`handle_parse_result` 均改用 `spec`）。
