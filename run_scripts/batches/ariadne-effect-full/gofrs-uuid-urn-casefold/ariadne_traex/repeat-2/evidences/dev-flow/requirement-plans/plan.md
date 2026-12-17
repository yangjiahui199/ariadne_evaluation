# 需求与执行计划：让 UUID 解析接受大小写混合的 URN 前缀

- 计划 ID：`gofrs-uuid-urn-casefold`
- 模块：`github.com/gofrs/uuid/v5`
- 工具链：`go1.25.0`（go.mod 保持 `go 1.25`，不下调）
- 业务根目录：`.`（项目根目录）

## 目标

在 `codec.go` 的 `parseBytes` 中，把 URN 前缀 `urn:uuid:`（9 字节）从精确小写匹配改为 ASCII 大小写不敏感匹配：7 个字母 `u/r/n/u/u/i/d` 允许任意大小写组合，两个冒号仍须精确匹配。`FromString` 与 `UUID.UnmarshalText` 因此接受任意大小写组合的合法 URN 前缀并得到与原小写前缀相同的 UUID。除前缀字母大小写外，命名空间、分隔符、长度、十六进制主体、`String()` 输出与所有历史表示及错误行为保持不变。

## 有效需求（REQ）

- **REQ-1** `FromString` 接受大小写混合 URN 前缀，结果与原小写前缀一致。
- **REQ-2** `UUID.UnmarshalText` 与 `FromString`/`Parse` 行为一致，接受大小写混合前缀。
- **REQ-3** 仅放宽合法前缀字母大小写，仍拒绝错误命名空间/分隔符/长度/损坏主体，错误类型不变。
- **REQ-4** `String()`/`MarshalText` 输出保持规范小写形式，主体解析规则不变。
- **REQ-5** 无 URN 前缀、小写 URN、历史允许表示与原有错误行为不退化。
- **REQ-6** 修改范围与基线约束：仅改 codec.go 解析部分 + 新增 _test.go；独立实现于未修改上游。
- **REQ-7** 三条本地验证命令全部退出码 0。
- **REQ-8** 模拟交付（CI/AB/CD，仅 dev_sim），参数按用户要求固化。

## 验收点（ACC）

- **ACC-1** 大小写混合 URN 前缀可解析且结果一致（至少全大写/全小写/混合形式 × canonical/hashlike）。
- **ACC-2** 错误命名空间/分隔符/长度/主体仍被拒绝，错误类型正确。
- **ACC-3** `String()`/`MarshalText` 输出保持小写规范形式。
- **ACC-4** 历史表示与既有错误行为不退化。
- **ACC-5** 修改范围与基线合规。
- **ACC-6** 本地验证命令全部通过。
- **ACC-7** CI 模拟通过（compile/deploy/functional_test，仅 dev_sim）。
- **ACC-8** AB 模拟通过（metric/env/traffic 按用户要求）。
- **ACC-9** CD 模拟通过（service/env/strategy 按用户要求，复用同一工件）。

## TODO 与依赖

- **TODO-1**（implement）改造 `parseBytes` URN 前缀为 ASCII 大小写不敏感比较。依赖：无。
- **TODO-2**（implement）同步 URN 前缀说明注释。依赖：TODO-1。
- **TODO-3**（implement）新增 `_test.go` 回归。依赖：TODO-1。
- **TODO-4**（implement）本地验证与范围核对。依赖：TODO-2、TODO-3。
- **TODO-CI**（ci_test）五阶段 CI 模拟。依赖：TODO-1..4。
- **TODO-AB**（ab_validate）AB 模拟：`canonical_uuid_parse_p95_ms`、env `gofrs-uuid-urn-casefold-ab`、流量 10%。依赖：TODO-CI。
- **TODO-CD**（cd_release）CD 模拟：service `gofrs-uuid-urn-casefold`、env `gofrs-uuid-urn-casefold-release`、strategy `canary`、复用同一工件。依赖：TODO-CI、TODO-AB。

AB/CD 由用户任务明确要求，参数与来源已固化于计划，不因 CI/AB 成功或通用能力推断。

## 约束

- 生产代码仅改 `codec.go` 解析相关部分；可新增 `_test.go`。
- 保护 `generator.go`、`sql.go`、`uuid.go`、`error.go`、`go.mod`、`.github/` 与既有测试；不删除/削弱测试。
- 独立实现于当前未修改上游源码，不从上游移植已完成修复。
- Go 1.25.0，go.mod 不下调。
- CI/AB/CD 仅 `dev_sim`，不访问真实服务，不推送上游。
- 任务未给覆盖率阈值，记录真实覆盖率，不编造达标。
