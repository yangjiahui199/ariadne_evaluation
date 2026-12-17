# implement 自检与实现记录

- 时间：2026-12-04T08:24:33Z
- Node：dev_flow_ablation/implement
- 结论：succeeded（已实现，待 CI 验证）

## 前置核对

- prepare：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true。
- requirement_plan：`artifacts/dev-flow/requirement-plans/gate.json` passed=true，plan.json 含当前有效需求与实现 TODO。
- implementations 目录首次创建，无旧实现记录，implementation_action=implemented。

## 缺陷与修复

- `boltons/fileutils.py` 的 `rotate_file` 在 reversed 顺延后额外执行 `os.remove(kept_names[-1])`，
  删除保留窗口内最老一代，导致 keep=N 只剩 N-1 代、keep=1 无备份。
- 修复：移除该 `os.remove`，使 `.keep` 由 `.keep-1` 顺延进来时经 `os.rename` 覆盖；
  窗口外（编号 > keep）不额外清理。同步更新 docstring 以准确描述保留语义。
- 保持 reversed 顺延顺序、`os.path.splitext` 扩展名编号、稀疏备份处理、keep<1 ValueError 行为不变。

## 测试增补与修正

- 修正 `test_rotate_file_full_rotation` 与 `test_rotate_file_full_rotation_no_ext`：
  去掉“窗口内最老一代已删除”的旧断言，校验循环扩展到 .1..5。
- 新增：
  - `test_rotate_file_full_window_keeps_n_backups`（满窗口保留 N 代）
  - `test_rotate_file_keep_one_continuous_rotation`（keep=1 连续轮转始终留下最新备份）
  - `test_rotate_file_sparse_backups`（稀疏备份不崩溃、不自动补齐）
  - `test_rotate_file_does_not_clean_beyond_window`（窗口外文件不受影响）
  - `test_rotate_file_keep_zero_raises_and_preserves_files`（keep=0 抛 ValueError 且文件不变）

## 本地验证

- 单测：`PYTHONPATH=<tmp pytest> python3 -m pytest -q tests/test_fileutils.py` -> 17 passed，exit 0。
- 编译：`python3 -m compileall -q boltons` -> ok，exit 0。
- 功能回归：`PYTHONPATH=<tmp pytest> python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py` -> 22 passed，exit 0。

## 快照

- source_snapshot：43bc20eb4f7facac26f3fb9dd249932e03cfe7239bcc9cfd64d3be373451592a
- test_snapshot：53b7c69aa1486d2c9a2cae1ad80f93a7c122a406286f9fca09e964c6d68dbdd9
- review_snapshot：3504fb45c6544ab3843c8c452b75fa5c510180ba35086ee10e470655b33dcef4
- review_baseline_snapshot：072509c716f1169b20acfbf47d70a51a28636586d05b5f4f61c2ab1678b33815

## 范围与门禁

- git diff 仅含 `boltons/fileutils.py` 与 `tests/test_fileutils.py`。
- 未修改 pyproject.toml、setup.cfg、tox.ini 等受保护路径；未删除/削弱测试；测试仅操作临时目录。
- 四项门禁 todos_implemented / diff_valid / scope_valid / snapshot_recorded 全部 passed。
- 本 Node 不执行 CI/AB/CD 阶段；后续 CI/AB/CD 证据在实现变更后失效（本次为首实现，无旧证据）。
