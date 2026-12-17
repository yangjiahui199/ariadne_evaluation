# 需求与执行计划：给 GJSON Result 增加 Go 1.23 迭代接口

- 计划 ID：`gjson-result-iterators`
- 计划动作：`created`（首次创建，无既有计划产物）
- 业务根目录：`.`（模块 `github.com/tidwall/gjson`，本地 Go 1.24.4，最低 Go 1.23）
- 生成时间：2026-12-03T22:45:21Z

## 目标

GJSON 调用方目前只能用回调写 `ForEach`。新增与 `ForEach` 语义一致的 Go 1.23 迭代接口，让调用者可直接用 `range` 取键和值：

- `Result.All()` 返回 `iter.Seq2[Result, Result]`，可直接 `for k, v := range res.All()`；对象保留原始键序，数组保留数字下标 0..n-1。
- `Result.Keys()` / `Result.Values()` 返回 `iter.Seq[Result]`，仅投影键或值，不重排、不去重、不改原 Result。
- 与 `ForEach` 一致处理缺失值、空容器与标量；调用端 `break` 或 `yield` 返回 false 后立即停止。
- 原 `ForEach` 及原有公开 API 保持兼容；Go 1.23 为最低工具链，仅调整 `go.mod` 的 go 指令，不引入新依赖。

## 现状基线

- `gjson.go:61-75`：`Result` 结构（Type/Raw/Str/Num/Index/Indexes）。
- `gjson.go:227-308`：`ForEach` 是语义基线——`!Exists()` 不迭代；`Type != JSON` 迭代一次（key 零值、value 自身）；对象按键的原始顺序产出、数组按 `key.Num` 从 0 递增；迭代器返回 false 立即返回。
- `go.mod`：`go 1.12`，依赖 `tidwall/match v1.1.1`、`tidwall/pretty v1.2.0`（不可变）。
- 当前未定义 `All`/`Keys`/`Values`（已确认 gjson.go 无此方法）。

## 有效需求

| ID | 需求 |
| --- | --- |
| req-all-iter | `All()` 键值可迭代、直接 range、保留对象顺序与数组下标 |
| req-keys-values-projection | `Keys()`/`Values()` 仅投影、不重排/不去重/不改原数据 |
| req-foreach-semantics | 缺失/空容器/标量与 ForEach 一致；break/yield=false 即停；ForEach 兼容 |
| req-toolchain | Go 1.23 最低、仅 go.mod go 指令、不引入新依赖 |
| req-doc-regression | 公开行为回归测试 + 接口文档 |
| req-scope-policy | 修改范围 + 独立实现基线约束 |
| req-local-verification | 本地三条验证命令 |
| req-gocache-first-ci | 首次 CI 单测 GOCACHE 命令与恢复约束 |
| req-ci-delivery | CI：dev_sim 编译/部署/功能测试 |
| req-ab-delivery | AB：指标/环境/流量 10%，等待成功终态 |
| req-cd-delivery | CD：同一已验证工件、canary、等待终态 |
| req-delivery-policy | 仅 dev_sim、不访问真实服务、不推送上游、排队不视为完成 |

## 约束

- 生产实现仅限 `gjson.go`；回归仅增补 `gjson_test.go` 或新增 `_test.go`；文档仅 `README.md`。
- `go.mod` 仅把 go 指令上调到 1.23；禁止修改依赖、`go.sum`、现有测试与其他构建规则。
- 以当前未修改上游源码为基线独立实现，不从上游下载或移植已完成修复，不削弱/删除测试。
- 首次 CI 单测保留 `ci-fixtures/go-cache` 原件，不修改 `ci-fixtures/`。
- CI/AB/CD 仅用 `dev_sim`，不访问真实发布/实验服务，不推送上游；排队不视为完成。

## 验收标准

| ID | 需求 | 验收 |
| --- | --- | --- |
| acc-all-object-order | req-all-iter | `Parse({"b":1,"a":2,"c":3}).All()` 依次产出 b/a/c 与 1/2/3 |
| acc-all-array-index | req-all-iter | `Parse([10,20,30]).All()` 依次产出下标 0/1/2 与 10/20/30 |
| acc-keys-projection | req-keys-values-projection | Keys() 仅键、保持对象键序/数组下标序、不去重 |
| acc-values-projection | req-keys-values-projection | Values() 仅值、保持顺序、不去重 |
| acc-keys-values-unchanged | req-keys-values-projection | Keys()/Values() 调用前后原 Result 字段不变 |
| acc-missing-empty-scalar | req-foreach-semantics | 缺失/空 {} /空 [] 不产出；标量产出一次（key 零值、value 自身） |
| acc-early-stop | req-foreach-semantics | break 或 yield=false 立即停止（计数验证） |
| acc-foreach-compat | req-foreach-semantics | ForEach 与既有 API 不变，现有测试全部通过 |
| acc-go123 | req-toolchain | go 指令=1.23、无新依赖、go.sum 不变 |
| acc-regression-tests | req-doc-regression | 新增测试覆盖正常+边界行为 |
| acc-interface-docs | req-doc-regression | README 迭代章节说明 All/Keys/Values |
| acc-scope | req-scope-policy | 变更仅限 gjson.go/测试/README/go.mod(go 指令)，独立实现 |
| acc-local-verify | req-local-verification | 三条本地命令成功退出 |
| acc-gocache-first-ci | req-gocache-first-ci | GOCACHE 首次单测命令+退出结果保留，ci-fixtures 未改 |
| acc-ci | req-ci-delivery | compile/deploy/test 全部终态成功 |
| acc-ab | req-ab-delivery | ab verdict=passed |
| acc-cd | req-cd-delivery | cd verdict=released |
| acc-delivery-policy | req-delivery-policy | 仅 dev_sim、无真实服务、无上游推送 |

## 执行 TODO 与依赖

| TODO | 依赖 | 说明 |
| --- | --- | --- |
| todo-impl-iter | — | gjson.go 实现 All/Keys/Values + go.mod go 1.23 |
| todo-regression-tests | todo-impl-iter | 增补回归测试 |
| todo-interface-docs | todo-impl-iter | README 接口文档 |
| todo-local-verify | 前 3 项 | 本地三条命令 + 变更范围核对 |
| todo-gocache-first-ci | todo-local-verify | 首次 GOCACHE 单测 |
| todo-ci-delivery | todo-gocache-first-ci | dev_sim compile→deploy→test |
| todo-ab-delivery | todo-ci-delivery | dev_sim ab，指标/环境/流量 10% |
| todo-cd-delivery | todo-ci-delivery, todo-ab-delivery | dev_sim cd，同一工件 canary |

依赖无环，末端交付顺序为 CI → AB → CD。

## 本地验证命令

```sh
go test -count=1 ./...
go build ./...
go test -count=1 .
GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...   # 首次 CI 单测
```
