完成。

implement 阶段已执行并核验通过，固定结果文件已写入 `succeeded`：

- **前置核验**：prepare 安装成功（`cli.snapshot_supported=true`，dev_sim 0.2.9）、需求计划 `result.json`/`gate.json` 均 succeeded。
- **代码实现（T1）**：`encode.go` 中 Float32/Float64 分支的 `strconv.FormatFloat` 由 `'f'` 改为 `'g'`（precision -1，bitSize 32/64），`floatAddDecimal` 仅在结果不含 `.` 且不含 `e`/`E` 时补 `.0`。
- **回归测试（T2）**：新增 `encode_float_test.go`，覆盖指数输出、整值浮点带小数点、位级往返、指数字面量重编码、小浮点/`nan`/`inf`/`-inf` 不变、`1e6`/`1e-5` 阈值与负零等边界。
- **本地验证（T3）**：`go build ./...`、`go test -count=1 ./...`、`go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .`、`go vet ./...`、`gofmt -l` 全部通过（exit 0）。
- **范围门禁**：review manifest 基线对比仅「新增 `encode_float_test.go`、修改 `encode.go`」，未触碰任何保护路径；四项实现门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 passed。

产物已落盘：`artifacts/dev-flow/implementations/`（`result.json`、`implementation.json`、`gate.json`、`source.json`、`changes.diff`、`changes.jsonl`、`input.json`、logs）与 `artifacts/dev-flow/worktree/`（`scope.json`、`baseline.json`）。

一个边界说明（不属于本阶段可改范围）：`math.MaxFloat32` 精确值的最短表示以 float64 解析后会略超 MaxFloat32，触发 `decode.go` 既有的 float32 范围检查（旧 `'f'` 格式同样如此），而 `decode.go` 在保护路径内，故回归测试的 float32 往返样本限定在正常范围，不引入该超范围样本，也未削弱现有测试。CI/AB/CD 交由后续节点执行。