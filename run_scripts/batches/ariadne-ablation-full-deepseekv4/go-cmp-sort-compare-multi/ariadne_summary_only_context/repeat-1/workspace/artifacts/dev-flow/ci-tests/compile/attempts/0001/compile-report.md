# compile 0001：本地构建 + dev_sim 模拟编译

## 本地构建（任务明确要求）

- `go build ./...` → 退出码 0，输出为空（无编译错误）。
- `go test -count=1 ./...`（构建后第二次）→ 退出码 0，全部包 ok / no test files。

## dev_sim 模拟编译

- 请求：`dev_sim compile create --repo google/go-cmp --ref ef32f4f63d33b011f697a9c59ac76206f92f50440c6a47b66b8fe5dc9043818c --target default`。
- request-id：`ci-ef32f4f6-compile-20261204165052`。
- task id：`compile_7c88a8ee0a66602ec0b99eea171e538f`。
- 终态：succeeded（4/4 阶段：checkout/dependencies/compile/package 全部 succeeded），progress 100%。
- artifact：`sim://artifacts/compile_7c88a8ee0a66602ec0b99eea171e538f`。
- 参数绑定：repo=google/go-cmp、ref=ef32f4f6…（T9 候选源码快照）、target=default。
