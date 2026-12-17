# rule_review — 变更范围与规则检查

- 基线 review 快照：`88388a3cad837b7c243ba0ff187741a5ace0285c1b06a91c0f40a7886eff1b08`（`artifacts/dev-flow/worktree/baseline.json`，生成于 2026-12-04T08:39:13Z，改动前捕获）
- 当前 review 快照：`4a4ab4214304ada5546d5d5e2e5620747cc261315b2af857dda076a3f7bc394f`（`review.manifest.json`，生成于 2026-12-04T08:51:30Z）
- 源码快照：`05ddf9f1ea42cebe99bd2edca1f06a1d31c90ab725806d6e5f972cd30d6dc5b1`
- 测试快照：`18e404819ed325fb270281eec9f296b20bb1837065b1cb07a11cd1b4b95a17f3`

## 变更文件清单（基线 manifest vs 当前 manifest）

| 路径 | 状态 |
| --- | --- |
| `CHANGELOG.md` | 修改 |
| `boltons/fileutils.py` | 修改 |
| `tests/test_fileutils.py` | 修改 |

无新增文件、无删除文件。其余文件与基线哈希完全一致。

## 规则核对

允许修改范围（plan.constraints.allowed_edit_paths）：
- `boltons/fileutils.py`（仅 rotate_file 相关逻辑）
- `tests/test_fileutils.py`（增补回归/修正断言）
- `CHANGELOG.md`

逐项核对：

1. `boltons/fileutils.py`：仅删除 `rotate_file` 末尾的
   `if os.path.exists(kept_names[-1]): os.remove(kept_names[-1])`（3 行），
   属于 rotate_file 保留代数逻辑，未触碰其他函数。
2. `tests/test_fileutils.py`：新增 `import pytest`；修正两处满窗口 `.5` 断言
   为保留内容；新增 5 个回归用例（full_window_keep / keep_one_multiple_rotations /
   sparse_backups / extension_numbering / keep_zero_raises），全部使用 `tmp_path`。
3. `CHANGELOG.md`：在 26.3.0 (unreleased) 段落新增一条 Fixed 条目描述 rotate_file 修复。

禁止项核对（plan.constraints.forbidden 与 protected_paths）：
- 未修改 `pyproject.toml` / `setup.cfg` / `tox.ini`（构建与依赖定义）——均未出现在变更清单。
- 未修改 `LICENSE` / `README.md` / `TODO.rst` / `docs/` / `misc/` / `.github/` /
  `.readthedocs.yaml` / `.gitignore` 等受保护路径。
- 未删除或削弱既有测试（既有断言仅从 `not exists` 修正为保留内容的正确语义，
  并新增用例；无 `@pytest.mark.skip`、无删用例）。

## 结论

真实差异仅涉及允许修改的三个文件，且生产代码变更仅限 rotate_file 逻辑，
未触碰构建/依赖定义与受保护路径，未删减测试。rule_review 通过。
