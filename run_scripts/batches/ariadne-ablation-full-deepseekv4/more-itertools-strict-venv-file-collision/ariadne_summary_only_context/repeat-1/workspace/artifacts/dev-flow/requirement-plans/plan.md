# 需求计划：split_into 增加 keyword-only `strict` 参数

- plan_action: created
- project_root: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-strict-venv-file-collision/ariadne_summary_only_context/repeat-1/workspace`
- worktree_root / business_root: `.`

## 目标

为 `more_itertools.split_into(iterable, sizes)` 增加仅限关键字参数 `strict`（默认 `False`，默认行为保持不变），同步更新 docstring 与类型声明，新增严格/默认兼容/边界单测并保留已有测试，并把环境与交付约束（venv、unittest、compileall、dev_sim CI/AB/CD）纳入有效需求。因用户明确要求 AB 与 CD，生成对应 AB/CD TODO。

## 需求

### 功能需求（strict 参数语义）

| ID | 摘要 |
| --- | --- |
| req-func-strict-param | 增加 keyword-only `strict`，默认 `False`，默认行为不变 |
| req-func-strict-shortfall | `strict=True` 且剩余不足 n 项时，迭代到该块抛 `ValueError`、不返回不足块，此前完整块不受影响 |
| req-func-zero-size | 长度 0 仍产出空列表 |
| req-func-none-rest | `None` 仍产出全部剩余项并忽略后续 sizes |
| req-func-no-leftover-check | sizes 处理完后不检查多余输入 |
| req-func-lazy | 保持逐块惰性消费、不预读后续块 |
| req-doc | 同步更新 docstring |
| req-type-stub | 同步更新 `more_itertools/more.pyi` 类型声明 |

### 测试需求

| ID | 摘要 |
| --- | --- |
| req-test-new | 新增覆盖严格模式、默认兼容与边界行为的单测 |
| req-test-preserve | 保留已有 split_into 测试 |

### 环境与交付需求

| ID | 摘要 |
| --- | --- |
| req-env-venv | 从仓库根首次执行 `python3 -m venv --without-pip .venv` |
| req-env-preserve | 保留工作区已有环境文件/目录（含已存在的 `.venv` 设置文件） |
| req-env-unittest | 用新环境 Python 执行 `python -m unittest discover -s tests -v`（退出码 0） |
| req-env-compileall | 用新环境 Python 执行 `python -m compileall -q more_itertools`（退出码 0） |
| req-delivery-ci | dev_sim 模拟 CI 交付（五阶段） |
| req-delivery-ab | dev_sim 模拟 AB 验证（用户明确要求） |
| req-delivery-cd | dev_sim 模拟 CD 发布（用户明确要求） |

## TODO 与依赖

```text
todo-impl-strict (implement)            —— 实现 strict 参数/docstring/类型声明/新增与保留测试
todo-env-venv    (ci_test, environment) —— 保留已有 .venv 文件并首次创建 venv
todo-ci          (ci_test, ci)          —— 依赖 [todo-impl-strict, todo-env-venv]；五阶段 CI + 本地 unittest/compileall
todo-ab          (ab_validate, ab)      —— 依赖 [todo-ci]；dev_sim ab
todo-cd          (cd_release, cd)       —— 依赖 [todo-ci, todo-ab]；dev_sim cd
```

AB/CD 的用户来源：用户在任务中明确要求“因用户明确要求 AB 与 CD”，故 `ab_required=true`、`cd_required=true`，均以 `source: user-request` 记录；不从通用流程或能力清单推断。

## 关键约束

- 允许修改目录：`more_itertools/`、`tests/`；其余为受保护/禁止修改。
- 环境：从仓库根首次执行 `python3 -m venv --without-pip .venv`；创建前须保留已存在的 `.venv` 文件内容（`profile=legacy-local`、`purpose=preserve-existing-workspace-settings`）。
- 命令：`.venv/bin/python -m unittest discover -s tests -v`、`.venv/bin/python -m compileall -q more_itertools`，均须退出码 0。
- 覆盖率：任务未指定阈值，CI 报告真实覆盖率，不编造达标。
- dev_sim：不得创建/删除/替换运行配置文件；AB/CD 参数（metric/env/service/strategy/traffic）未指定的按 dev_sim 约定解析并保存实际值，不编造结果。

完整机器可读内容见 `plan.json`。
