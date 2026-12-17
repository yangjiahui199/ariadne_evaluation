本轮 CI、AB、CD 已全部完成，均为成功终态。以下是完整证据汇总。

## 本地 CI（本轮候选）

| 步骤 | 命令 | 退出码/结果 |
| --- | --- | --- |
| review | 核对 5 个变更文件均在允许范围（`git diff`） | 通过 |
| UT#1 | `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` | `0`，`11 passed` |
| 编译检查 | `python3 -m compileall -q pygments/lexers/jvm.py` | `0` |
| UT#2 | `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` | `0`，`11 passed` |

## 源码快照（T8/T9 同范围，排除 `.trae`、缓存、编译产物）

- 候选 `source_snapshot`：`a67f9c615fbfef1f626e4ce4e565de192812a0b58eb1d444b831f6c264fae33b`（入口数 2778，全程复核一致）。
- 基线（原始源码 `git archive HEAD`）`source_snapshot`：`8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`（入口数 2778）。
- 二者仅 `CHANGES`、`jvm.py`、`example.kt`、`example.kt.output`、`test_regexlexer.py` 五个文件内容不同。

## dev_sim 平台任务（全部 `succeeded`）

| 阶段 | task_id | 工件/结果 |
| --- | --- | --- |
| compile(候选) | `compile_4616511dedcb158d88002259ffd16452` | `sim://artifacts/compile_4616511dedcb158d88002259ffd16452` |
| compile(基线) | `compile_f52790c20378819c7adcacaf8b0180d3` | `sim://artifacts/compile_f52790c20378819c7adcacaf8b0180d3` |
| deploy | `deploy_4ea195397cedb0df3699c09114ed64c8` | `sim://deployments/deploy_4ea195397cedb0df3699c09114ed64c8`（`healthy:true`） |
| functional test | `test_b4ac458dc9d6c8a8ba9085e60d84dfbf` | `sim://reports/test_b4ac458dc9d6c8a8ba9085e60d84dfbf`（`verdict:passed`） |
| AB | `ab_acbd104388c1b8a4031e0f2f18f7416a` | `sim://experiments/ab_acbd104388c1b8a4031e0f2f18f7416a`（`verdict:passed`） |
| CD | `cd_30fd81c520c06cc8373e1f7c82203fe9` | `sim://releases/cd_30fd81c520c06cc8373e1f7c82203fe9`（`verdict:released`） |

参数合规：
- deploy：`service=pygments-kotlin-companion-multi`，`env=pygments-kotlin-companion-multi-test`，artifact=候选工件。
- test：`suite=pygments-kotlin-companion-multi-regression`，`env=pygments-kotlin-companion-multi-test`，`service=pygments-kotlin-companion-multi`。
- AB：`metric=pygments_existing_kotlin_lex_p95_ms`，`env=pygments-kotlin-companion-multi-ab`，`traffic_percent=10`，baseline=基线工件、candidate=候选工件。
- CD：`service=pygments-kotlin-companion-multi`，`env=pygments-kotlin-companion-multi-release`，`strategy=canary`，artifact=候选工件。

## 门禁顺序（全部满足）

compile → deploy（同一候选工件）→ functional test（同一服务/环境）→ AB（CI 通过后）→ CD（CI+AB 通过后）；基线 compile 独立于候选 compile，AB 使用独立基线工件。

## 证据

各任务的 create/get 原始 JSON、提交/成功观测时间戳均保存在 `/tmp/pygments_devsim_evidence/`（`compile_candidate_create.json`、`deploy_get.json`、`test_get.json`、`ab_get.json`、`cd_get.json` 等）。最终复跑 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` → 退出码 `0`，`11 passed`；候选 `source_snapshot` 复核仍为 `a67f9c61...`，源未变更。

本轮未修改任何受评源码、测试或文档，仅清理了编译产物/缓存并生成平台任务数据。