修复与交付全部完成。

## 代码修复

`boltons/fileutils.py` 的 `rotate_file` 中，轮转循环之后那段 `os.remove(kept_names[-1])` 会在刚把 `.N-1` 顺延进 `.N` 后立刻删掉它，导致只剩 `keep-1` 代、`keep=1` 时甚至没有备份。修复为去掉这段多余删除，让顺延循环自己完成「最老一代被本次顺延进来的备份替换」，且不触碰窗口之外的文件。

变更范围（仅允许的文件）：
- `boltons/fileutils.py` — 删除 3 行多余逻辑
- `tests/test_fileutils.py` — 更新 2 个既有 full-rotation 用例的断言（`.5` 现在应存在且内容为顺延结果），并新增 5 个回归测试（`keep=1` 连续轮转、`keep=0` 报错且不改文件、窗口外文件不被清理、满窗口丢最老一代、稀疏备份保留）
- `CHANGELOG.md` — 在 unreleased 段增加一条 Fixed 记录

## 本地验证（全部通过）

- `pytest -q tests/test_fileutils.py` → `17 passed`
- `python3 -m compileall -q boltons` → OK
- `pytest -q tests/test_fileutils.py tests/test_pathutils.py` → `22 passed`

## 模拟交付（dev_sim）

- **CI**：变更范围仅上述三文件；候选源码快照 `4354f6b5…7b7c`（repo `mahmoud/boltons`）
  - compile `compile_e5c830e3…` → succeeded，工件 `sim://artifacts/compile_e5c830e3ac4527971ceadb1588422bed`
  - deploy `deploy_a081f498…` → succeeded，`healthy=true`（env `boltons-rotation-retention-test`）
  - test `test_45f33b85…` → `verdict=passed`（suite `boltons-rotation-retention-regression`，service `boltons-rotation-retention`）
- **AB**：基线为未修改源码独立编译工件 `sim://artifacts/compile_9c0253fd…`，候选为 CI 通过工件
  - ab `ab_a5c15e3d…` → `verdict=passed`（metric `rotate_file_typical_p95_ms`，env `boltons-rotation-retention-ab`，traffic 10%）
- **CD**：发布同一 CI/AB 验证过的工件（未重新编译）
  - cd `cd_bac792de…` → `verdict=released`（service `boltons-rotation-retention`，env `boltons-rotation-retention-release`，strategy `canary`）

所有阶段均到终态成功，未访问真实发布/实验服务、未推送上游。