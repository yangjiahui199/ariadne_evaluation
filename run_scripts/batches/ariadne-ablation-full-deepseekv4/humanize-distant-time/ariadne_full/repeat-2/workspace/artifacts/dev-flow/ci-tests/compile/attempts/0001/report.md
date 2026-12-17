# compile 报告（attempt 0001）

## 结论：succeeded

- task_id：`compile_24b45f7af817df265766473c79ac9d80`
- request_id：`ci-compile-20261205T101117Z`
- repo：`python-humanize/humanize`
- ref：`170131d3a5e3d53137f091e1a6811c6ed24c39d64f4d4867eb883378e4577881`（= 当前候选 source_snapshot，可追溯到本次提交内容）
- target：`default`
- artifact：`sim://artifacts/compile_24b45f7af817df265766473c79ac9d80`

四阶段全部 succeeded（checkout → dependencies → compile → package），`error=null`。原始响应见 `create.json`、`get.json`、`metrics-*.json`。

本地构建命令（`python3 -m compileall -q src/humanize`）已在 unit_test 阶段执行并通过（AC-6），本地与平台编译证据独立。
