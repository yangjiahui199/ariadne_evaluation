# compile 报告（attempt 0001）

- 状态：passed
- 平台任务：`compile_3e65481f1092a13fe4e6f352002d0219`（request-id `ci-test-compile-20261128T010203Z-73d70d51`）
- 参数：repo=`jmespath/jp`、ref=`f2b858aa3409fba59bdf1f3666398b3a2c58a78340b485f1a0487cef486b5bb8`（source_snapshot）、target=`default`
- 终态：`succeeded`，progress 100%，checkout/dependencies/compile/package 四阶段均 succeeded。
- artifact：`sim://artifacts/compile_3e65481f1092a13fe4e6f352002d0219`

## 本地构建（本轮要求）

- `make build`（`go build ./...`）退出码 0。
- `go build -o jp .`（重建 `./jp`，供 `make test` 的 jp-compliance 使用）退出码 0。
- 真实输出见 `local-build.log`。

## 原始证据

- `create.json`、`get.json`（终态）、`metrics.0.json`..`metrics.8.json`（每 5 分钟观测）。
