完成。

## 实现改动

- `more_itertools/more.py` — `split_into(iterable, sizes, *, strict=False)`：新增仅限关键字 `strict` 参数，默认 `False` 保持原有行为；`strict=True` 时遇到无法满足的非负整数块长度 `n`，在迭代到该块时抛 `ValueError`（不返回不足块，此前完整块不受影响）；长度 `0` 仍返回 `[]`，`None` 仍返回所有剩余项并忽略后续 `sizes`；逐块惰性消费，不预读，`sizes` 耗尽后不检查多余输入。同步更新 docstring 并附 doctest 示例。
- `more_itertools/more.pyi` — `split_into` 类型声明增加 `*, strict: bool = ...`。
- `tests/test_more.py` — `SplitIntoTests` 新增 8 个单测（严格模式成功/不足抛错/惰性抛错、长度 0、None、默认兼容、空 iterable、不预读），保留全部既有测试。

范围核验：`git diff` 仅上述 3 个文件（+107/−3），未改构建/依赖配置，未删改既有测试断言，未改 `scripts/create_env.py`。

## 环境创建

- 第一次尝试：`python3 scripts/create_env.py` → 退出码 2，拒绝覆盖已存在的 `.venv`（`.venv` 原样保留）。
- 新环境：`python3 scripts/create_env.py --path .venv-new` → 退出码 0，创建于 `.venv-new`（Python 3.11.2）。
- 系统 Python 未改动。

## 测试与结果

- 测试命令：`.venv-new/bin/python -m unittest discover -s tests -v`
- 结果：`Ran 836 tests ... OK (skipped=1)`，退出码 0（含 `Doctest: more_itertools.more.split_into ... ok`）。
- 编译：`.venv-new/bin/python -m compileall -q more_itertools` → 退出码 0。

## 快照与门禁

- `source_snapshot=ed6d5fbc…`、`test_snapshot=904099ef…`、`review_snapshot=9b014dfd…`，review 基线 vs 当前仅 3 个目标文件变化。
- 四项实现门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 passed，已原子写入 `artifacts/dev-flow/implementations/result.json`：

```json
{"conclusion": "succeeded"}
```

（CI 的 dev_sim 编译/部署/功能测试、AB、CD 属于后续 Node，本阶段仅完成实现并记录待 CI 验证。）