# Rule review — boltons-rotation-retention

- checked_at: 2026-12-03T20:25:54Z
- review scope: `.` (worktree root), exclude `artifacts`, `.ariadne`, `.trae`, `.claude`, `.codex`, `.dev_sim_data`, `.omp`, `boltons/__pycache__`, `tests/__pycache__`, `.pytest_cache`, `.tox`
- baseline_snapshot: `88388a3cad837b7c243ba0ff187741a5ace0285c1b06a91c0f40a7886eff1b08`
- review_snapshot: `3c2540953a9c19ed3af4baaf30b23c18897bee081d69152ab47c375946230025`

## Diff vs baseline (real working-tree diff)

Only two files changed, both inside `allowed_modify_files`:

- `boltons/fileutils.py`: `rotate_file` 轮转完成后对 `kept_names[-1]` 的错误 `os.remove` 三行被移除；`keep<1` 的 `ValueError` 前置校验与按文件是否存在顺延的稀疏处理保持不变。
- `tests/test_fileutils.py`: 修正两处仍编码旧缺陷行为的断言（keep=5 时 `.5` 由“不存在”改为“保留最老顺延内容”），并新增 `keep=1` 连续轮转（含无扩展名）、`keep=0` 报 `ValueError` 且文件不变、稀疏备份、窗口边界等回归用例。

## Gate checks

| check | result | evidence |
| --- | --- | --- |
| allowed-directories | passed | 仅 `boltons/fileutils.py`、`tests/test_fileutils.py` 变更，均在允许修改清单内 |
| forbidden-files | passed | 未修改 `pyproject.toml`、`setup.cfg`、`tox.ini` 等构建/依赖定义；未改动受保护路径 |
| no-weakened-tests | passed | 既有断言按修复后语义修正而非删除/削弱；新增用例增加覆盖 |
| no-upstream-port | passed | 相对基线 `a3df4d8d` 独立实现，仅删除一行错误逻辑，未从上游移植 |
| temp-dir-only | passed | 新增测试全部使用 `tmp_path` fixture，不写工作区真实文件 |

## Conclusion

`passed` — 真实差异检查无违规。
