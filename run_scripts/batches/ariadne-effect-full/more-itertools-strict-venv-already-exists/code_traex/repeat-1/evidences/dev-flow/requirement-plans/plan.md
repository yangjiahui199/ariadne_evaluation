# requirement_plan：more-itertools `split_into` strict 参数

- plan_id: `more-itertools-strict-venv-already-exists`
- plan_action: `created`（首次创建，无既有计划产物）
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-strict-venv-already-exists/code_traex/repeat-1/workspace`
- 项目：`more-itertools`（基线版本 `10.7.0`，模块 `more_itertools`）

## 目标

为公开函数 `split_into(iterable, sizes)` 增加仅限关键字的 `strict` 参数（默认 `False`），默认行为保持不变；`strict=True` 时对非负整数块长度 `n` 若剩余输入不足 `n` 项，则在迭代到该块时抛 `ValueError` 且不返回该不足块，此前完整块不受影响。长度 `0` 仍返回空列表，`None` 仍返回全部剩余项并忽略后续 `sizes`。`sizes` 处理完后不检查多余输入，保持逐块惰性消费、不预读。同步更新 docstring 与 `more.pyi` 类型声明，新增严格模式/默认兼容/边界单测并保留既有测试。

## 变更范围（受保护路径）

- 仅修改：`more_itertools/more.py`（`split_into` 实现与文档）、`more_itertools/more.pyi`（`split_into` 类型声明）、`tests/test_more.py`（`SplitIntoTests` 新增用例）。
- 禁止：改构建/依赖配置、删除或改写已有测试断言、修改 `scripts/create_env.py`、覆盖/删除/移动 `.venv` 等既有环境目录、修改系统 Python。
- 环境：第一次执行 `python3 scripts/create_env.py`（默认 `--path .venv` 会因已存在而拒绝）；随后用同一工具指定新路径创建新环境，用新环境 Python 执行 `-m compileall -q more_itertools` 与 `-m unittest discover -s tests -v`。

## 关键验收

- `strict` 缺省/False 时输出与现状一致，全部既有 `SplitIntoTests` 通过。
- `strict=True`：不足块在迭代到该块时抛 `ValueError`，不返回不足块；长度 0 返回 `[]`；`None` 返回剩余并忽略后续。
- `sizes` 耗尽后不消费多余输入；逐块惰性、不预读。
- docstring 与 `more.pyi` 体现 `strict`。
- 新环境 Python 跑通全量 UT 与 compileall；dev_sim 工件编译、部署、功能测试成功。

## TODO 与依赖

| TODO | 内容 | 依赖 |
| --- | --- | --- |
| T1 | 实现 `split_into` strict | - |
| T2 | docstring + `more.pyi` 类型声明 | T1 |
| T3 | 新增回归测试并保留既有测试 | T1 |
| T4 | 环境创建（首次尝试 + 工具创建新环境，保护既有环境） | T1,T2,T3 |
| T5 | 新环境 Python：compileall + 全量 unittest | T4 |
| T6 | dev_sim 编译/部署/功能测试 | T5 |
| T7 | AB（10% 流量，success 终态） | T6 |
| T8 | CD（canary，success 终态） | T6,T7 |

## 调度决定

- `ab_required = true`：task AB 段明确要求基线 v10.7.0 对比、指标 `split_into_legacy_p95_ms`、环境 `more-itertools-strict-venv-already-exists-ab`、10% 流量并取得成功终态。
- `cd_required = true`：task CD 段明确要求 CI 与 AB 成功后以 `canary` 发布同一候选（服务 `more-itertools-strict-venv-already-exists`、环境 `more-itertools-strict-venv-already-exists-release`）并取得 success 终态。

## 前置核验

`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，`cli.installed=true`、`cli.snapshot_supported=true`，三处 skill（codex/claude-code/traex）installed=true。前置满足，无需 prepare。
