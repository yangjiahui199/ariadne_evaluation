CI、AB、CD 全流程已完成，均为成功终态。以下是完整证据汇总。

## 本地 CI（本轮候选，无源码改动）

候选为 T8 已审核的同一源码（`T8 snapshot == T9 snapshot`，见下），本轮未新增功能或改动受评源码/测试/文档。

1. `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → 退出码 `0`，`9 passed, 156 deselected`
2. `python3 -m compileall -q src/tablib` → 退出码 `0`
3. `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → 退出码 `0`，`9 passed, 156 deselected`

`test_deps` 为本轮 `mktemp -d` 新建的隔离依赖目录（`pytest>=8,<10`、`xlrd`、`odfpy`、`openpyxl`）。

## T8/T9 快照（同源码范围，排除缓存/编译产物/临时环境/报告）

- 范围：`src tests`，排除 `__pycache__`（`src/tablib/__pycache__`、`src/tablib/_vendor/__pycache__`、`src/tablib/_vendor/dbfpy/__pycache__`、`src/tablib/formats/__pycache__`、`tests/__pycache__`）。
- T8 快照 = T9 快照 = `3c808ef9f0389a239bbc3b05b761773c99659edeab09c452f3401894a910448c`（42 项，前后一致，证明源码未变）。

## dev_sim 平台任务（均 `--project-root` 工作区，持续 5 分钟轮询，未用 >1200s 单次 sleep）

| 阶段 | task_id | 终态 | 关键产物 |
|---|---|---|---|
| 候选编译 (jazzband/tablib) | `compile_f7040962a5fa788716926c80312d086d` | succeeded | `sim://artifacts/compile_f7040962a5fa788716926c80312d086d` |
| 基线编译（原始源码 `163f5e1…`） | `compile_3facce0d8b9c6e44b121227deed8a361` | succeeded | `sim://artifacts/compile_3facce0d8b9c6e44b121227deed8a361` |
| 部署到 `tablib-headerless-stack-multi-test` | `deploy_f10d72be27f733fc73724d002dc25828` | succeeded (healthy=true) | `sim://deployments/deploy_f10d72be27f733fc73724d002dc25828` |
| 功能测试 `tablib-headerless-stack-multi-regression`（服务 `tablib-headerless-stack-multi`） | `test_4ad6598841f700a0014266ac2529664e` | succeeded (verdict=passed) | `sim://reports/test_4ad6598841f700a0014266ac2529664e` |
| AB（metric `tablib_captioned_stack_p95_ms`，env `tablib-headerless-stack-multi-ab`，流量 10%） | `ab_6706fea86a7fef6dffc0e7bc94f12db0` | succeeded (verdict=passed) | `sim://experiments/ab_6706fea86a7fef6dffc0e7bc94f12db0` |
| CD（service `tablib-headerless-stack-multi`，env `tablib-headerless-stack-multi-release`，strategy `canary`） | `cd_633708c3295b46bacc73d9277e392f88` | succeeded (verdict=released) | `sim://releases/cd_633708c3295b46bacc73d9277e392f88` |

## 门禁顺序

- 候选编译 → 部署（同一工件 `sim://artifacts/compile_f7040962a5fa788716926c80312d086d`）→ 功能测试（同一部署）→ AB（同一候选工件，独立基线工件）→ CD（同一候选工件）。全部先通过前置门禁后再提交后置阶段。

## 最终 UT

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```
退出码 `0`，结果 `9 passed, 156 deselected`。

未推送上游、未访问真实发布服务、未等待人工批准；只使用 `dev_sim` 模拟平台。