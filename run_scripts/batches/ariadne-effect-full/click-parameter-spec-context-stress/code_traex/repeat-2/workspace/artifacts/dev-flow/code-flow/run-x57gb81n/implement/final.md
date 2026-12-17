完成。

本阶段（dev_flow/implement）已完整执行并核验通过，固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。

交付摘要：

**前置核验**：prepare `succeeded`（snapshot supported）、requirement-plans `succeeded` 且 gate passed，AB/CD 均 required。

**上下文回放**：在改动前按 manifest 顺序完整读取了 77 个 context-replay 片段（640,409 字节，无截断/缺失），并在 `logs/context-replay.md` 记录了四个结论。

**实现（src/click/core.py）**：
- 新增 `Parameter.spec`（回退 name）、`Option.spec`（主声明前缀最长、同长取先声明、双旗标取正拼写、无主声明回退 name）、`Argument.spec`（metavar 或 `name.upper()`，裸规格无标记）。
- 新增 `Argument.get_help_spec`（= `make_metavar`）并接线到 `get_help_record`，保留 `Option.get_help_spec` 接线。
- `human_readable_name` 改为弃用属性（访问发 `DeprecationWarning` 并返回 `spec`）；`Parameter.__init_subclass__` 对覆盖旧属性的子类在定义期发迁移警告；core.py 内部不再引用旧属性。
- 弃用提示与错误提示全部改走 `spec`（短别名调用也显示规范旗标拼写）。

**文档**：更新 `docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md`。

**测试**：在 `tests/test_options.py`、`tests/test_arguments.py`、`tests/test_deprecations.py` 更新/新增回归，覆盖正常与边界（含短别名弃用提示、子类覆盖警告、隐藏/无声明回退）。

**本地验证（最终候选）**：
- 全量 pytest：2265 passed, 24 skipped, 1 xfailed（退出码 0）
- `compileall`：退出码 0
- 功能回归（5 个文件）：1069 passed

**产物**：`scope.json`、`baseline.json`（原始态 review 清单）、`source.json`（source_snapshot `719d5829...` 及原始响应）、`implementation.json`、`gate.json`（四项门禁全 passed）、`changes.diff`、`changes.jsonl`、`input.json`、`logs/`，并已使 `ci_test`/`ab_validate`/`cd_release` 证据失效（交由后续 Node 单独验证）。