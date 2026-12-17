# rule_review 变更范围检查

- 执行时间：2026-11-28T09:38:44Z
- baseline_snapshot：`d35959260d40914cb3ee1c8da80c781b07997fd594f928f792e388c2b2f1bc6f`（`artifacts/dev-flow/worktree/baseline.json`，61 项）
- review_snapshot：`943e356e0cc65727ad68324a4ff692d6121dd392a8085fafb243e63d4e10bb6c`（当前 61 项）
- source_snapshot：`86eed5a52bab48d32a6156ba81d1891475b3a5bf4f6119dae8e5b40f16fcc0c9`
- test_snapshot：`d8e10c936349dd22017f678864bf58624725802a93ad5709926b14aa4d657e24`

## 范围核对

基线清单与当前 review 清单逐项比对（sha256/type）：

- 变更文件（2）：
  - `src/platformdirs/unix.py`（生产，允许）
  - `tests/test_unix.py`（测试，允许）
- 新增文件：无
- 删除文件：无

`git diff --name-only` 结果与上述一致，仅 `src/platformdirs/unix.py`、`tests/test_unix.py`。

## 规则核对

- 允许修改目录：生产 `src/platformdirs/unix.py`、测试 `tests/test_unix.py`；可选 changelog（未使用）。
- 禁止文件（pyproject.toml / tox.toml / setup.* / windows.py / macos.py / android.py / ios.py 等）：均未变更。
- 未删除或削弱既有测试（test_unix.py 仅增补 24 行，无删除；`git diff` 无删除行）。
- 未改动构建/依赖定义；未下载或移植上游修复（生产仅本地实现）。

## 结论

rule_review **passed**：真实差异检查无违规。
