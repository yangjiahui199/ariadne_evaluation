# 修复 TOML 编码器的大浮点数指数表示与往返转换

TOML 编码器把大浮点值始终输出为定点小数，既拉长文本，也不能保留读入时的指数形式。需要让公共编码入口生成合法、可往返的紧凑浮点表示。

## 功能与兼容性

1. 使用公共 `Marshal` 和 `Encoder` 编码很大或很小的有限浮点数时，使用合法的指数格式；覆盖 float32、float64、正负和多位有效数字。
2. 指数表示不额外拼接 `.0`；普通的整值浮点数仍编码为 TOML 浮点数而不是整数。
3. 编码结果重新 Decode 后，float32 和 float64 都回到对应原始精度；用指数形式读取的大值重新编码可保留合法指数形式。
4. 不改变现有小浮点和 `inf`/`nan` 特殊值语义；保留公共 API。

## 修改范围与本地验证

- 生产代码只改 `encode.go` 的浮点输出相关部分；允许新增独立 `_test.go` 回归，不修改外部 TOML 测试语料、解码器或依赖。
- 基线是当前给定的未修改上游源码。以当前代码为基础独立实现，不从上游下载或移植已完成的修复，不修改原项目构建和依赖定义，也不删除或削弱测试。
- 运行本地单测 `go test -count=1 ./...`，本地构建或编译检查 `go build ./...`，功能回归 `go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .`；新增测试要覆盖本需求的主要正常与边界行为。

## 模拟交付（全程自动执行）

- **CI**：检查变更范围，在最终候选上通过上述本地命令；使用 **`dev_sim`** 模拟编译，取得候选工件后部署到测试环境 `burntsushi-toml-float-exponent-test`，并在就绪的同一部署上运行模拟功能测试（套件 `burntsushi-toml-float-exponent-regression`，服务 `burntsushi-toml-float-exponent`）。候选编译使用仓库名 `BurntSushi/toml` 和可追溯到本次提交内容的源码快照或版本标识。
- **AB**：只在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。AB 必须使用指标 `toml_small_config_encode_p95_ms`、环境 `burntsushi-toml-float-exponent-ab`、流量 10%。等待实验成功终态。
- **CD**：只在同一候选的 CI 和 AB 都成功后提交，发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。CD 使用服务 `burntsushi-toml-float-exponent`、环境 `burntsushi-toml-float-exponent-release`、策略 `canary`；等模拟发布进入终态再报告结果。
- CI 平台任务、AB 和 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务由你自动提交并跟踪，无需人批准或确认；遇到可恢复失败先查证并继续，不能因排队就报告完成。需要等待时周期查询，不以单次长时间 `sleep` 代替监控。
