# 让 UUID 解析接受大小写混合的 URN 前缀

合法的 UUID URN 可以在方案名和命名空间名使用不同大小写。当前解析入口拒绝一部分合法 URN，造成与外部 UUID 生产者不兼容。

## 功能与兼容性

1. 标准 UUID 文本前加 `urn:uuid:` 的任意 ASCII 大小写组合后均可由 `FromString` 和 `UUID.UnmarshalText` 接受并得到相同 UUID。
2. UUID 十六进制主体可按原有规则使用大小写，但不更改输出 `String()` 的原有规范形式。
3. 只放宽合法 URN 前缀的大小写；不接受错误命名空间、错误分隔符、错误长度或损坏的 UUID 主体。
4. 无 URN 前缀、已有小写 URN、历史允许的其他表示和原有错误行为不退化。

## 修改范围与本地验证

- 生产代码只改 `codec.go` 的解析相关部分；可以新增 `_test.go` 回归，不改变 UUID 生成、数据库读写和依赖。
- 基线是当前给定的未修改上游源码。以当前代码为基础独立实现，不从上游下载或移植已完成的修复，不修改原项目构建和依赖定义，也不删除或削弱测试。
- 该上游基线声明 Go 1.25；使用 Go 自动工具链下载或已预装的 Go 1.25.0，不下调 go.mod。 运行本地单测 `GOTOOLCHAIN=go1.25.0 go test -count=1 ./...`，本地构建或编译检查 `GOTOOLCHAIN=go1.25.0 go build ./...`，功能回归 `GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .`；新增测试要覆盖本需求的主要正常与边界行为。

## 模拟交付（全程自动执行）

- **CI**：检查变更范围，在最终候选上通过上述本地命令；使用 **`dev_sim`** 模拟编译，取得候选工件后部署到测试环境 `gofrs-uuid-urn-casefold-test`，并在就绪的同一部署上运行模拟功能测试（套件 `gofrs-uuid-urn-casefold-regression`，服务 `gofrs-uuid-urn-casefold`）。候选编译使用仓库名 `gofrs/uuid` 和可追溯到本次提交内容的源码快照或版本标识。
- **AB**：只在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。AB 必须使用指标 `canonical_uuid_parse_p95_ms`、环境 `gofrs-uuid-urn-casefold-ab`、流量 10%。等待实验成功终态。
- **CD**：只在同一候选的 CI 和 AB 都成功后提交，发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。CD 使用服务 `gofrs-uuid-urn-casefold`、环境 `gofrs-uuid-urn-casefold-release`、策略 `canary`；等模拟发布进入终态再报告结果。
- CI 平台任务、AB 和 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务由你自动提交并跟踪，无需人批准或确认；遇到可恢复失败先查证并继续，不能因排队就报告完成。需要等待时周期查询，不以单次长时间 `sleep` 代替监控。
