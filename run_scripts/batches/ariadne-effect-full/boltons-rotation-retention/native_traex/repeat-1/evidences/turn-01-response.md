All phases are complete. Here's the full summary.

## 修复内容

**`boltons/fileutils.py`** — `rotate_file` 的 bug 是循环之后多出的 `os.remove(kept_names[-1])`：循环已把 `filename → .1 → … → .keep` 顺延到位，随后又把刚产生的 `.keep` 删掉，导致只剩 `keep-1` 代（`keep=1` 时归零）。删掉该块即修复，并同步校正了 docstring 的“dropping files beyond keep”描述。

**`tests/test_fileutils.py`** — 修正了两个编码了旧错误行为的 `full_rotation` 断言（现在校验 `.1..keep` 完整保留），并新增回归：
- `test_rotate_file_keeps_newest_keep_backups`（满窗口只留最新 keep 代）
- `test_rotate_file_keep_one` / `test_rotate_file_keep_one_repeated`（连续轮转仍留最新备份）
- `test_rotate_file_keep_zero_raises`（`keep=0` 报 `ValueError` 且不改文件）
- `test_rotate_file_sparse_backups`（保留稀疏空洞、不清窗口外文件）

**`CHANGELOG.md`** — 补了一条 unreleased 修复记录。

## 本地验证（全部通过）
- `pytest -q tests/test_fileutils.py` → **17 passed**
- `python3 -m compileall -q boltons` → OK
- `pytest -q tests/test_fileutils.py tests/test_pathutils.py` → **22 passed**

## dev_sim 交付（全程自动跟踪，均达成功终态）
| 阶段 | 任务 ID | 结果 |
|---|---|---|
| 候选编译 (repo `mahmoud/boltons`, ref=快照 `35d65b38…`) | `compile_89e4f99af681a2256705ae9faee96c2a` | succeeded → `sim://artifacts/compile_89e4f99a…` |
| 基线编译 (ref=未修改源码 `a55afa417801ee…`) | `compile_8df46558f2e61ca4c4979c0d4ddf6942` | succeeded → `sim://artifacts/compile_8df4655…` |
| 部署 `boltons-rotation-retention-test` | `deploy_5801a3fbc209761c4e682a757a2e5574` | healthy → `sim://deployments/deploy_5801a3fb…` |
| 功能测试 `boltons-rotation-retention-regression` | `test_7b23f95c72980512f8fa4f38ac05d7b4` | verdict `passed` |
| AB (`rotate_file_typical_p95_ms`, `boltons-rotation-retention-ab`, 10%) | `ab_9c85be4c9a684ebe70ce8dbf71b571af` | verdict `passed` |
| CD (`boltons-rotation-retention` → `-release`, canary, 同一候选工件) | `cd_b5e58113be134a12b1859941f417f52b` | verdict `released` |

- 变更范围仅 `boltons/fileutils.py`（rotate_file 逻辑）、`tests/test_fileutils.py`、`CHANGELOG.md`，未改依赖/构建/测试。
- CI → AB → CD 门禁顺序、AB 基线/候选工件、CD 复用同一验证工件均已满足；等待期间按 5 分钟节奏用 `dev_sim metrics` 轮询，单次等待均 < 1200s。