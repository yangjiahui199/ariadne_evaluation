# rule_review 0001 — 变更范围与规则核对

- 状态：passed
- 生成时间：2026-11-28T08:59:09Z

## 结论

变更范围仅为 `src/platformdirs/unix.py` 与 `tests/test_unix.py`，无违规。

## 证据

### 1. git diff 范围

`git diff --name-only` 仅两文件：

- `src/platformdirs/unix.py`
- `tests/test_unix.py`

`git diff --stat`：unix.py 11 insertions / 3 deletions；test_unix.py 12 insertions / 0 deletions。

### 2. review 快照 manifest 与基线逐文件比对

- 基线：`d35959260d40914cb3ee1c8da80c781b07997fd594f928f792e388c2b2f1bc6f`（artifacts/dev-flow/worktree/baseline.json，61 项）
- 当前：`0a60a7040cf452349434d6b4022dfe9efd0bebccda22ff4c08d75f021caa0bfe`（61 项）

逐文件 SHA-256 比对结果：

- changed：`src/platformdirs/unix.py`、`tests/test_unix.py`
- added：无
- removed：无

### 3. 规则核对

| 规则 | 结果 |
| --- | --- |
| 仅改 allowed_edits（unix.py + test_unix.py） | 通过 |
| 未改构建/依赖定义（pyproject.toml/tox.toml/pylock.toml 等） | 通过（diff 与 manifest 均无） |
| 未删弱既有测试（test_unix.py 仅新增 12 行） | 通过 |
| 未动 Windows/其他后端（windows.py/macos.py/android.py/ios.py 等无变化） | 通过 |
| 未新增/删除/改名业务文件（manifest added/removed 为空） | 通过 |
| 临时 version.py 已清理，未纳入 diff | 通过（`test -e src/platformdirs/version.py` 为 ABSENT） |

## 快照

- source_snapshot：`a55b83d528ec895be00c0f53d625641b22d265500540e12802f7e97f5f045edd`
- test_snapshot：`5926584d03aed74f6c537aa6b57df555a2f1b690aaf943a706e1d3c4c076d521`
- review_snapshot：`0a60a7040cf452349434d6b4022dfe9efd0bebccda22ff4c08d75f021caa0bfe`
