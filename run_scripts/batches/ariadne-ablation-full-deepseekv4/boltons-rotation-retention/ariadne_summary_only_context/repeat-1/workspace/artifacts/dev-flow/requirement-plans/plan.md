# 需求与执行计划：boltons-rotation-retention

- 计划 ID：`boltons-rotation-retention`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/boltons-rotation-retention/ariadne_summary_only_context/repeat-1/workspace`
- 基线源码：`a3df4d8d66858fc1b0689ddfd4765a4c00f18279`（未修改上游源码，独立实现修复）
- AB 要求：是（用户明确要求）
- CD 要求：是（用户明确要求）

## 目标缺陷

`boltons/fileutils.py::rotate_file(filename, *, keep=N)` 当前在轮转完成后错误删除窗口内最老一代（`kept_names[-1]`），导致只保留 N−1 代备份；`keep=1` 时甚至无任何备份。修复目标是：轮转产生的 `.1` 为本次活动文件，已有各代顺延，窗口内最老一代被本次顺延进来的备份替换，且不额外清理窗口之外文件。

## 有效需求

| ID | 需求 | 来源 |
| --- | --- | --- |
| req-rotate-keep | 修复 keep=N 保留代数错误：`.1` 为本次活动文件、各代顺延、窗口内保留 N 代、不清理窗口外文件 | task |
| req-keep1 | keep=1 连续轮转始终留下内容准确的最新备份 | task |
| req-naming | 有扩展名编号插扩展名前、无扩展名编号追加末尾，保留与顺序规则一致 | task |
| req-sparse | 保留稀疏备份（空洞代）行为，只顺延实际存在的文件 | task |
| req-keep0 | keep=0（keep<1）报 ValueError 且不改变已有文件 | task |
| req-local-verify | 临时目录 pytest>=8,<10 + PYTHONPATH 跑单测/compileall/功能回归，新增测试覆盖正常与边界 | task |
| req-ci | CI：dev_sim 编译取候选工件、部署 boltons-rotation-retention-test、功能套件 boltons-rotation-retention-regression | task（用户明确要求） |
| req-ab | AB：指标 rotate_file_typical_p95_ms、环境 boltons-rotation-retention-ab、流量 10%、成功终态 | task（用户明确要求） |
| req-cd | CD：发布同一验证工件、服务 boltons-rotation-retention、环境 boltons-rotation-retention-release、策略 canary | task（用户明确要求） |

## 验收标准

完整验收见 `plan.json` 的 `acceptance`。要点：

1. `rotate_file(filename, keep=N)` 后：`.1`=原 `filename` 内容，`.i` 顺延到 `.i+1`，`.N`=原 `.N-1` 内容，最终保留 N 代；`filename` 消失；编号大于 N 的文件不被删除/改名/新增。
2. `keep=1` 连续轮转始终留下最新且内容准确的 `.1`。
3. 有/无扩展名编号规则与保留顺序一致。
4. 稀疏备份只顺延实际存在的文件，不报错、不额外创建/清理。
5. `keep<1` 抛 `ValueError` 且文件不变。
6. 本地验证三条命令全部通过，新增测试覆盖主要正常与边界行为。
7. CI 五阶段 + artifact_alignment 全部通过，compile 返回候选工件，deploy healthy=true，functional verdict=passed。
8. AB 六项门禁通过，verdict=passed，metric/env/traffic/baseline/candidate 符合要求。
9. CD verdict=released，service/artifact/env/strategy 与 CI/AB 一致。

## TODO 与依赖

| ID | 类型 | 标题 | 依赖 |
| --- | --- | --- | --- |
| todo-impl-rotate | implement | 修复 rotate_file 保留代数逻辑 | — |
| todo-impl-tests | implement | 修正并增补 rotate_file 回归测试 | todo-impl-rotate |
| todo-ci | ci_test | 五阶段 CI 验证当前候选 | todo-impl-rotate, todo-impl-tests |
| todo-ab | ab_validate | AB 对比验证候选工件 | todo-ci |
| todo-cd | cd_release | CD 发布已验证工件 | todo-ci, todo-ab |

### CI 参数

- compile：repo=`boltons`，ref=`<source_snapshot>`，target=`default` → 候选 artifact
- deploy：service=`boltons-rotation-retention`，env=`boltons-rotation-retention-test`，artifact=`<compile_artifact>`，healthy=true
- functional_test：suite=`boltons-rotation-retention-regression`，service=`boltons-rotation-retention`，env=`boltons-rotation-retention-test`，verdict=passed

### AB 参数

- metric=`rotate_file_typical_p95_ms`，env=`boltons-rotation-retention-ab`，traffic_percent=10
- baseline=`<baseline_artifact>`（用户指定或已存在基线），candidate=`<compile_artifact>`（当前 CI 工件）

### CD 参数

- service=`boltons-rotation-retention`，artifact=`<compile_artifact>`（同一验证工件），env=`boltons-rotation-retention-release`，strategy=`canary`

## 约束

- 生产代码仅修改 `boltons/fileutils.py` 中 rotate_file 相关逻辑。
- 允许修改：`boltons/fileutils.py`、`tests/test_fileutils.py`、`CHANGELOG.md`。
- 禁止：修改构建/依赖定义、删除或削弱测试、从上游移植修复、测试写工作区真实文件（只操作临时目录）。
- 其余工作区文件只读。

## 本地验证命令

```bash
# 临时目录安装依赖
pip install --target <tmpdeps> 'pytest>=8,<10'
# 单测
PYTHONPATH=<tmpdeps> python -m pytest tests/test_fileutils.py
# 编译检查
python -m compileall boltons tests
# 功能回归
PYTHONPATH=<tmpdeps> python -m pytest tests/test_fileutils.py tests/test_pathutils.py
```
