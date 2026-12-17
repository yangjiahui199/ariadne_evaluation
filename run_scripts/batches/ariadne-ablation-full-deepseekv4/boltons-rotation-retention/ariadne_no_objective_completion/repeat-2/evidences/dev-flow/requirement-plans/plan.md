# 需求计划：修复 rotate_file(..., keep=N) 备份保留代数 bug

- plan_id: `boltons-rotate-file-retention`
- 状态：首次创建（created）
- 业务根目录：`.`（boltons/ 源码包、tests/ 测试、CHANGELOG.md 变更记录）
- 构建后端：flit_core.buildapi；测试运行器：pytest

## 缺陷根因（已只读复现确认）

`boltons/fileutils.py` 的 `rotate_file` 在顺延完成后额外执行
`os.remove(kept_names[-1])`，删除了保留窗口内最老的一代（而非窗口外文件）。

- keep=5 满窗口轮转后：`.5`（由 `.4` 顺延而来）被误删，只剩 4 个备份（N-1）。
- keep=1 轮转后：`.1` 刚被创建即被删除，无备份。
- 只读复现（临时目录，未改动仓库代码）证实上述行为；移除该额外删除后，满窗口 keep=5 保留 5 个备份、keep=1 保留最新备份、稀疏空洞不被填充。

## 有效需求

- R1 轮转保留代数：`.1` 为本次活动文件，已有各代顺延，窗口内最老一代被顺延备份替换，不额外清理窗口外文件。
- R2 keep=1 连续多次轮转后始终留下最新且内容准确的备份。
- R3 有扩展名编号插入扩展名前（root.N.ext），无扩展名同样规则。
- R4 保留稀疏备份行为；keep=0 报 ValueError 且不改变已有文件；测试只操作临时目录。
- R5 修改范围与独立性：生产代码仅 rotate_file 逻辑；可增补 tests/test_fileutils.py 回归、更新 CHANGELOG.md；以未改源码为基线独立实现，不改构建/依赖定义，不删减测试。
- R6 本地验证命令纳入验收（临时目录装 pytest>=8,<10 → 单测 → compileall → 功能回归）。
- R7 CI：检查变更范围、在最终候选通过本地命令、dev_sim 编译（mahmoud/boltons + 源码快照）、部署 boltons-rotation-retention-test、同部署跑 boltons-rotation-retention-regression。
- R8 AB（用户明确要求）：CI 全过后提交，指标 rotate_file_typical_p95_ms、环境 boltons-rotation-retention-ab、流量 10%，基线=未改源码独立编译工件、候选=CI 工件。
- R9 CD（用户明确要求）：CI 与 AB 均成功后发布同一已验证工件（不重编译），服务/环境/策略=boltons-rotation-retention / boltons-rotation-retention-release / canary。
- R10 流程仅 dev_sim，不访问真实服务，不推上游。

## 验收标准

- A1 满窗口 keep=5 保留 5 个备份且内容正确顺延（非 N-1）。
- A2 稀疏备份顺延且不填充空洞、不额外清理。
- A3 keep=1 多次轮转始终留最新准确备份。
- A4 扩展名/无扩展名命名与顺序正确。
- A5 keep=0 报 ValueError 且文件不变。
- A6 变更范围仅限 rotate_file 逻辑、tests/test_fileutils.py、CHANGELOG.md，不触构建/依赖、不删减测试。
- A7 四条本地命令全部退出码 0，新增测试覆盖正常与边界。
- A8 CI 五阶段全过（rule_review/unit_test/compile/deploy/functional_test），参数与工件正确。
- A9 AB 参数正确（metric/env/traffic，baseline≠candidate）且 succeeded。
- A10 CD 同一工件、service/env/strategy 正确且 released。
- A11 仅 dev_sim，无真实服务访问，无上游推送，测试只用临时目录。

## 实现与交付 TODO（含依赖）

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| T1 | implement | 修复 rotate_file 保留代数逻辑 | - |
| T2 | implement | 增补回归并修正既有满窗口断言 | T1 |
| T3 | implement | 更新 CHANGELOG.md | T1 |
| T4 | ci/rule_review | 检查变更范围 | T1,T2,T3 |
| T5 | ci/unit_test | 本地验证命令 | T4 |
| T6 | ci/compile | dev_sim compile | T5 |
| T7 | ci/deploy | 部署测试环境 | T6 |
| T8 | ci/functional_test | 跑回归套件 | T7 |
| T9 | ab | 对照实验 | T8 |
| T10 | cd | 发布同一工件 | T8,T9 |

## 约束

- 允许修改：`boltons/fileutils.py`（仅 rotate_file）、`tests/test_fileutils.py`、`CHANGELOG.md`。
- 禁止：修改 `pyproject.toml`/`setup.cfg`/`tox.ini` 等构建与依赖定义；删除或削弱测试；下载或移植上游修复。
- 平台：仅 dev_sim；不访问真实服务；不推上游。
- 测试隔离：新增测试仅操作临时目录。

## 本地验证命令

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py
python3 -m compileall -q boltons
PYTHONPATH="$test_deps" python3 -m pytest tests/test_fileutils.py tests/test_pathutils.py
```

> 本阶段仅产出需求计划、验收标准、实现 TODO 与门禁结果，不做代码实现，也不执行后续 CI/AB/CD。
