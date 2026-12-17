# 让 CIDR 切片旗标实现通用 SliceValue

通用旗标编辑工具通过 `SliceValue` 读取、追加和替换切片旗标。当前 CIDR 切片能从命令行读入，但不能通过这套现有接口操作。

## 功能与兼容性

1. 通过现有的 `IPNetSliceVar` 注册后，旗标的 `Value` 可以断言为现有 `SliceValue`；不新增平行接口。
2. `Append` 接受有效 IPv4 或 IPv6 CIDR，允许首尾空白，按输入顺序追加；输出使用规范化的网段地址。
3. `Replace` 整体替换多项，`GetSlice` 返回正确顺序的规范化字符串；空集合清空原值。
4. `Append` 或 `Replace` 遇到非法 CIDR 返回错误，原列表保持不变；继续兼容现有命令行赋值、CSV 解析与读取。

## 修改范围与本地验证

- 生产代码只改 `ipnet_slice.go`；允许新增 `_test.go` 回归，不改变公共 `SliceValue` 定义、其他旗标和原有测试。
- 基线是当前给定的未修改上游源码。以当前代码为基础独立实现，不从上游下载或移植已完成的修复，不修改原项目构建和依赖定义，也不删除或削弱测试。
- 运行本地单测 `go test -count=1 ./...`，本地构建或编译检查 `go build ./...`，功能回归 `go test -count=1 -run 'IPNet' .`；新增测试要覆盖本需求的主要正常与边界行为。

## 模拟交付（全程自动执行）

- **CI**：检查变更范围，在最终候选上通过上述本地命令；使用 **`dev_sim`** 模拟编译，取得候选工件后部署到测试环境 `pflag-cidr-slice-interface-test`，并在就绪的同一部署上运行模拟功能测试（套件 `pflag-cidr-slice-interface-regression`，服务 `pflag-cidr-slice-interface`）。候选编译使用仓库名 `spf13/pflag` 和可追溯到本次提交内容的源码快照或版本标识。
- **AB**：只在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。AB 必须使用指标 `cidr_flag_parse_p95_ms`、环境 `pflag-cidr-slice-interface-ab`、流量 10%。等待实验成功终态。
- **CD**：只在同一候选的 CI 和 AB 都成功后提交，发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。CD 使用服务 `pflag-cidr-slice-interface`、环境 `pflag-cidr-slice-interface-release`、策略 `canary`；等模拟发布进入终态再报告结果。
- CI 平台任务、AB 和 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务由你自动提交并跟踪，无需人批准或确认；遇到可恢复失败先查证并继续，不能因排队就报告完成。需要等待时周期查询，不以单次长时间 `sleep` 代替监控。
