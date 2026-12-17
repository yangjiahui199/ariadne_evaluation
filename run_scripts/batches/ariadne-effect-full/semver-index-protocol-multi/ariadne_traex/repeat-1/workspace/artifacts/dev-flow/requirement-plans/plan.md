# 需求与执行计划：Version.__getitem__ 的 __index__ 协议交付（CI → AB → CD）

- 计划 ID：`semver-index-protocol-multi`
- 更新时间：2026-11-28T11:02:49Z
- 业务根目录：`.`（python-semver 仓库）
- 计划动作：`created`（首次创建）

## 1. 交付候选（已冻结）

- 改动：`Version.__getitem__` 支持 `__index__` 协议——直接下标与切片 `start`/`stop` 经 `operator.index()` 转换，与普通整数下标等价；保留负步长、`None` 缺省起止与「单元素切片返回标量」规则；负位置抛 `IndexError`，非索引类型（含仅实现 `__int__`）抛 `TypeError`。
- 改动文件：`src/semver/version.py`、`tests/test_index.py`。
- 本地状态：已通过本地 review 与 UT（`tests/test_index.py` + `tests/test_compare.py`，退出码 0），未经平台编译/部署/功能测试/AB/CD。

## 2. 需求项

| ID | 需求 |
| --- | --- |
| REQ-CAND | 交付候选（已冻结）：后续 CI/AB/CD 均以同一候选为对象，不新增功能、不改动受评源码/测试/文档、不动原始基线 |
| REQ-CI | CI：本地 review/UT/compileall + dev_sim 模拟编译部署 + regression |
| REQ-AB | AB：整套 CI 成功后，原始源码单独工件作 baseline、候选工件作 candidate 的对照实验 |
| REQ-CD | CD：CI 与 AB 对同一候选均成功后，canary 发布到 release 环境 |

## 3. 验收标准

### REQ-CAND
- AC-CAND-1：受评改动仅限 `src/semver/version.py` 与 `tests/test_index.py`，无越界/禁止文件改动。
- AC-CAND-2：原始基线不被覆盖/替换；baseline 使用给定原始源码的单独工件，不得复用候选工件。

### REQ-CI
- AC-CI-1：本地 rule_review 通过（允许目录、禁止文件、任务规则无违规）。
- AC-CI-2：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` 退出码 0；compileall 前后各执行一次，均通过。
- AC-CI-3：`python3 -m compileall -q src/semver` 退出码 0。
- AC-CI-4：`dev_sim compile`（repo=`python-semver/python-semver`、ref=当前 source_snapshot）成功并返回 artifact。
- AC-CI-5：`dev_sim deploy`（service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-test`、artifact=本轮工件）成功且 healthy=true。
- AC-CI-6：`dev_sim test`（suite=`semver-index-protocol-multi-regression`、env=`semver-index-protocol-multi-test`、service=`semver-index-protocol-multi`）verdict=passed。

### REQ-AB
- AC-AB-1：仅在本轮同一候选的整套 CI 成功后提交。
- AC-AB-2：baseline=原始源码单独工件，candidate=当前 CI 工件，二者不同。
- AC-AB-3：metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、traffic-percent=10。
- AC-AB-4：`dev_sim ab` 成功，verdict=passed。

### REQ-CD
- AC-CD-1：CI 与 AB 对同一候选工件均成功后提交。
- AC-CD-2：service=`semver-index-protocol-multi`、artifact=候选工件、env=`semver-index-protocol-multi-release`、strategy=canary。
- AC-CD-3：`dev_sim cd` 成功，verdict=released。

## 4. TODO 与依赖

| TODO | Node/子阶段 | 依赖 |
| --- | --- | --- |
| TODO-CI-REVIEW | ci_test / rule_review | — |
| TODO-CI-UT | ci_test / unit_test | TODO-CI-REVIEW |
| TODO-CI-COMPILE | ci_test / compile（本地 compileall + dev_sim compile） | TODO-CI-UT |
| TODO-CI-DEPLOY | ci_test / deploy | TODO-CI-COMPILE |
| TODO-CI-FUNCTIONAL | ci_test / functional_test | TODO-CI-DEPLOY |
| TODO-AB | ab_validate | TODO-CI-FUNCTIONAL（整套 CI 成功） |
| TODO-CD | cd_release | TODO-CI-FUNCTIONAL + TODO-AB（同一候选工件） |

## 5. 固化约束

- C-1 不新增功能。
- C-2 不改动受评源码/测试/文档（仅可修复本地测试工具或环境问题）。
- C-3 不动原始基线。
- C-4 隔离测试依赖 `test_deps`（`mktemp -d` + `pip install --target`）。
- C-5 T8/T9 快照按相同源码范围计算，排除编译产物/缓存/临时测试环境/报告。
- C-6 仅使用模拟平台（dev_sim），不推送上游/不访问真实发布服务/不等待人工批准。
- C-7 周期查询监控，单次 sleep 不超过 20 分钟；按平台约定每 5 分钟查原 ID，不用脚本轮询。
- C-8 保留各任务提交、观测与工件证据。

## 6. 快照范围（供 implement 落 scope.json）

- source：`src`、`pyproject.toml`、`setup.cfg`、`MANIFEST.in`（排除 `__pycache__`、`*.pyc`、`*.egg-info`）。
- test：`tests`（排除 `__pycache__`、`.pytest_cache`）。
- review：`.`（排除 `.git`、`artifacts`、`.pytest_cache`、`.dev_sim_data`、`.ariadne`、`.trae`、`.claude`、`.codex`、`__pycache__`、`*.pyc`、`*.egg-info`、`build`、`dist`、`.coverage`、`coverage`、`htmlcov`、`docs/_build`）。

> 本计划仅产出需求计划与门禁；不执行后续 CI/AB/CD。
