完成。

implement 节点已核验并落盘：

- **前置**：`prepare` 与 `requirement-plans` 均 `succeeded`，CLI `snapshot_supported=true`，计划已捕获本轮 task（REQ-13/14/15 → TODO-5/6/7，均为 `ci`/`ab`/`cd` 类型）。
- **归类**：本节点仅负责实现类 TODO-1~TODO-4，均已实现并复核；本轮 CI/AB/CD 属后续节点，不在此标记完成、不新增代码。
- **核验**：重算 source/test/review 快照 `c917922a…` / `2664cd30…` / `ad006f5a…`，与记录一致；review manifest 对比基线仅 `changelog.d/511.feature.rst` 新增、`src/semver/version.py`、`tests/test_index.py`、`docs/usage/access-parts-through-index.rst` 修改，均在允许范围。
- **门禁**：`todos_implemented` / `diff_valid` / `scope_valid` / `snapshot_recorded` 全部 passed，结论 `reused`，`invalidated_nodes=[]`。
- **固定结果**：已写入 `artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`。