# rule_review：rotate_file 保留代数修复候选的变更范围检查

- 状态：passed
- 基线 review 快照：`88388a3cad837b7c243ba0ff187741a5ace0285c1b06a91c0f40a7886eff1b08`（未修改上游源码，来自 `artifacts/dev-flow/worktree/baseline.json`）
- 当前 review 快照：`4356237b82f22bbd672a20d153c0297ccb113089c773a48222f290feda5c9acd`（2026-11-27T11:13:14Z 重算，与 implementation 产物一致）
- 当前 source 快照：`942f3e8fe6a3fe9fa3f0c6d535de8dee9a9eaebb189b912a01fc1c76d26d21b3`
- 当前 test 快照：`0aa48601835d444f530fdfa66e947ad4a99e9eca9e76eee66a781edd0cf42c7e`

## 检查结论

1. `git diff --name-status` 仅 3 个文件被修改（M），无新增、无删除、无重命名：
   - `CHANGELOG.md`
   - `boltons/fileutils.py`
   - `tests/test_fileutils.py`
2. 生产代码改动仅位于 `boltons/fileutils.py` 的 `rotate_file`：移除末尾 `if os.path.exists(kept_names[-1]): os.remove(kept_names[-1])`，并修正 docstring 描述。shift 循环本身实现保留窗口语义。
3. 测试改动仅 `tests/test_fileutils.py`：修正 2 处编码缺陷行为的旧断言（`.5` 由「不存在」改为「存在且为顺延进来的备份」），新增 4 个回归用例（keep=1 连续、窗口最老代保留且窗口外不清除、稀疏备份、keep=0 抛 ValueError 且不改文件）。`git diff --numstat` 为 +63/-4，无删除或削弱既有测试。
4. 文档改动仅 `CHANGELOG.md`：unreleased 段追加 rotate_file 修复说明（+1 行）。
5. 未触碰任何禁止路径：`pyproject.toml`、`setup.cfg`、`tox.ini`、`.readthedocs.yaml`、`.github/`、`setup.py`（grep 命中为空）。
6. review 范围（业务根 `.`，排除 artifacts/.dev_sim_data/.ariadne/.trae/.claude/.codex/.omp/__pycache__/.pytest_cache）内无新增未跟踪文件；git 未跟踪项仅 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`，均在排除范围内。

## 结论

变更范围与 `artifacts/dev-flow/requirement-plans/plan.json` 的 REQ-5（CON-1/2/3/4）一致：生产代码只改 `boltons/fileutils.py` 的 rotate_file 相关逻辑，允许范围内的测试与文档变更，未修改构建/依赖定义，未删除或削弱测试，未从上游下载或移植修复。rule_review 通过。
