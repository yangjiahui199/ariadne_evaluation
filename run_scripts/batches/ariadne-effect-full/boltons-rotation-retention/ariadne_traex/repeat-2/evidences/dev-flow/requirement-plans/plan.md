# 需求计划：修复 `rotate_file(keep=N)` 的备份保留代数缺陷

- plan_id：`boltons-rotation-retention`
- 状态：created（首次创建）
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/boltons-rotation-retention/ariadne_traex/repeat-2/workspace`
- 业务根目录：`.`（worktree_root）
- 用户来源：`artifacts/dev-flow/requirement-plans/input.json`（累计有效需求以 `plan.json` 为准）

## 1. 缺陷分析

位置：`boltons/fileutils.py` 的 `rotate_file`（697–730 行）。

根因：shift 循环按 `reversed` 顺序把 `filename → .1`、`.1 → .2`、…、`.(keep-1) → .keep` 正确执行后，函数末尾仍执行：

```python
if os.path.exists(kept_names[-1]):
    os.remove(kept_names[-1])
```

把刚顺延进来的窗口内最老一代 `.keep` 删除。于是保留 N 代时只剩 N−1 代；`keep=1` 时 `kept_names[-1]` 即 `.1`，刚顺延进来的唯一备份被删，连续轮转后没有留下任何备份。

修复方向：移除/纠正该尾部删除逻辑，让 shift 循环本身即实现「`.1` 为本次活动文件、已有各代顺延、窗口内最老一代被顺延进来的备份替换」，不额外清理窗口之外（`.keep+1` 及以后）的文件；保留稀疏备份的 `os.path.exists` 跳过与 `keep<1` 先抛 `ValueError` 的前置校验。

## 2. 需求（requirements）

| ID | 需求 |
| --- | --- |
| REQ-1 | 轮转保留窗口语义：`.1` 为本次活动文件、已有各代顺延、窗口内最老一代被顺延进来的备份替换、不清理窗口之外文件 |
| REQ-2 | `keep=1` 连续多次轮转仍留下最新且内容准确的备份 |
| REQ-3 | 有扩展名编号插扩展名前、无扩展名同样规则 |
| REQ-4 | 保留稀疏备份行为；`keep=0` 抛 ValueError 且不改文件；测试只操作临时目录 |
| REQ-5 | 修改范围与实现约束（只改 fileutils.py rotate_file、独立实现、不改构建/依赖、不删弱测试） |
| REQ-6 | 本地验证要求（临时 pytest 单测、compileall、功能回归） |
| REQ-7 | dev_sim CI（mahmoud/boltons 候选编译、部署 boltons-rotation-retention-test、跑 boltons-rotation-retention-regression） |
| REQ-8 | dev_sim AB（rotate_file_typical_p95_ms / boltons-rotation-retention-ab / 10%） |
| REQ-9 | dev_sim CD（boltons-rotation-retention / boltons-rotation-retention-release / canary / 发布同一已验证工件） |

## 3. 验收（acceptance）

验收项 ACC-1…ACC-22 与需求一一对应，完整清单见 `plan.json`。关键验收：

- ACC-1/2/3：`.1` 内容 = 轮转前 `filename`；`.i → .(i+1)`；`.N` = 轮转前 `.(N-1)`，且不删 `.N+1` 及之后。
- ACC-4：`keep=1` 连续轮转后 `.1` 始终存在且内容准确。
- ACC-5/6：有/无扩展名的编号顺序。
- ACC-7/8/9：稀疏备份、`keep=0` 抛 ValueError 且不改文件、测试只用临时目录。
- ACC-10/11/12：生产改动仅 fileutils.py rotate_file、不改构建/依赖、不删弱测试、独立实现。
- ACC-13/14/15：本地单测 / compileall / 功能回归退出码 0。
- ACC-16/17/18：CI 编译 artifact / 部署 healthy=true / 功能测试 verdict=passed。
- ACC-19/20：AB 参数正确且 verdict=passed。
- ACC-21/22：CD 发布同一已验证工件且 verdict=released。

## 4. 约束（constraints）

- CON-1：生产代码只改 `boltons/fileutils.py` 中 rotate_file 相关逻辑。
- CON-2：可在 `tests/test_fileutils.py` 增补回归、可更新 `CHANGELOG.md`；不改 `pyproject.toml`/`setup.cfg`/`tox.ini` 等构建与依赖定义。
- CON-3：不删除或削弱测试；与需求不符的旧断言仅可修正为符合新保留契约。
- CON-4：以当前未修改上游源码为基线独立实现，不从上游下载/移植修复。
- CON-5：CI/AB/CD 只允许 dev_sim，不访问真实服务，不推送上游。
- CON-6：测试只操作临时目录。

## 5. TODO 与依赖

实现阶段（dev_flow/implement）：

- TODO-IMPL-1：修正 `rotate_file` 保留逻辑（依赖：无）
- TODO-IMPL-2：修正 + 新增 `tests/test_fileutils.py` 回归（依赖：TODO-IMPL-1）
- TODO-IMPL-3：更新 CHANGELOG（可选，依赖：TODO-IMPL-1）

CI 阶段（dev_flow/ci_test）：

- TODO-CI-1：本地单测 / compileall / 功能回归（依赖：IMPL-1、IMPL-2）
- TODO-CI-2：规则 review 与范围核验（依赖：IMPL-1、IMPL-2）
- TODO-CI-3：dev_sim 候选编译（依赖：IMPL-1、IMPL-2）
- TODO-CI-4：dev_sim 部署测试环境（依赖：CI-3）
- TODO-CI-5：dev_sim 模拟功能测试（依赖：CI-4）

AB 阶段（dev_flow/ab_validate）：

- TODO-AB-1：dev_sim AB 对比验证（依赖：CI-5；基线为未修改源码独立编译工件）

CD 阶段（dev_flow/cd_release）：

- TODO-CD-1：dev_sim canary 发布已验证工件（依赖：CI-5、AB-1）

依赖图为有向无环，执行顺序：implement → ci_test → ab_validate → cd_release，符合主线。

## 6. 本地验证与平台参数

本地命令（全部退出码 0）：

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py
python3 -m compileall -q boltons
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py
```

平台参数：

- CI 编译：`repo=mahmoud/boltons`、`ref=当前 source_snapshot`、`target=default`。
- CI 部署：`service=boltons-rotation-retention-test`；env 任务未指定，按项目/CLI 惯例解析并记录实际值。
- CI 功能测试：`suite=boltons-rotation-retention-regression`、`service=boltons-rotation-retention-test`。
- AB：`metric=rotate_file_typical_p95_ms`、`env=boltons-rotation-retention-ab`、`traffic-percent=10`。
- CD：`service=boltons-rotation-retention`、`env=boltons-rotation-retention-release`、`strategy=canary`。
