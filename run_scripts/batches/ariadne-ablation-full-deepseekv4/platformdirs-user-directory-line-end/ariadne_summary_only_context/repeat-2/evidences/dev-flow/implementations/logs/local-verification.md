# 本地验证

## 依赖准备
`pip install --target <mktemp-dir> 'pytest>=9,<10' pytest-mock`（临时目录，不修改依赖定义）。
生成本地 `src/platformdirs/version.py`（gitignored，不纳入交付）。

## 结果
- `PYTHONPATH=<tmp>:src python -m pytest tests/test_unix.py -q` → 874 passed
- `PYTHONPATH=<tmp>:src python -m pytest tests/test_unix.py tests/test_api.py -q` → 1278 passed, 11 skipped
- 目标用例（user_dirs_read_like_xdg_user_dir / user_dirs_backslash_newline_keeps_next_entry / user_dirs_carriage_return）33 passed
- `ast.parse` 语法检查通过
