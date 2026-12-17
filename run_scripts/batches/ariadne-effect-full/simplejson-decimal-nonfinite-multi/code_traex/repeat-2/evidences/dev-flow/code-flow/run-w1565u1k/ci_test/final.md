完成。

ci_test 五阶段已全部通过并核验，固定结果已落盘。

**执行摘要**

- **rule_review**：真实差异核验，review 快照 `596f7104…` 对比基线 `4d32cb19…` 仅 4 个允许文件变更（`encoder.py`、`_speedups.c` Decimal 分支、`test_decimal.py`、`index.rst`），无禁止文件、无依赖变更、无 C 编码器禁用。
- **unit_test**：`REQUIRE_SPEEDUPS=1` 构建退出码 0，wiring 检查（`c_make_encoder`/`c_make_scanner` 均非 None）通过，`_cibw_runner` 456 tests OK (skipped=71)，C 路径 + 纯 Python 路径，跨后端 acceptance 检查全部通过。
- **compile**：`compile_945f6a8568c0d314e01abd62ef1120c4` succeeded，`ref` 与 `source_snapshot` 一致，artifact `sim://artifacts/compile_945f6a8568c0d314e01abd62ef1120c4`。
- **deploy**：`deploy_3c0870b07610cb19c131d519b02006c8` succeeded，`healthy=true`，artifact 与 compile 产物一致。
- **functional_test**：`test_8078228a050dbdc5fd568fa8503f35fc` succeeded，`verdict=passed`，suite/env/service 与部署一致。

产物：`ci.json`、`gate.json`、`results.jsonl`、各阶段 `attempts/0001/` 证据与原始 CLI 响应均已保存；`artifact_alignment` 通过。

固定结果已原子写入 `artifacts/dev-flow/ci-tests/result.json`：
```json
{"conclusion": "succeeded"}
```