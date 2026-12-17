AB 任务已提交并在后台等待观测中。

**当前进度（CI 已全部成功）**：
- 本地 CI：pytest(163 passed) → compileall → pytest(163 passed)，退出码均 0
- 候选编译：`compile_f12d6d27f9c392e2dd6c3d1d2d9d3b61` → 工件 `sim://artifacts/compile_f12d6d27f9c392e2dd6c3d1d2d9d3b61`（ref=候选源码快照 `92d9aee5…`）
- 基线编译：`compile_d1177e8055c879ad7e4d20bcf8dc6352` → 工件 `sim://artifacts/compile_d1177e8055c879ad7e4d20bcf8dc6352`（ref=基线提交 `f3c7138…`）
- 部署：`deploy_062d7bd3163e34badd1cd1c96c5eabd8` 成功（`semver-index-protocol-multi-test`，healthy=true）
- 功能测试：`test_c0bf532a4c03414938c8282df5ad759d` 成功（verdict=passed，套件 `semver-index-protocol-multi-regression`）
- AB：`ab_fd061b5b455dd55ba89da521ab7bcedb` 已提交（metric=`semver_existing_version_access_p95_ms`，env=`semver-index-protocol-multi-ab`，traffic=10%，预计 ~3.8h）

正在按周期查询等待 AB 终态；后台一次性等待结束后我会继续核对并推进。