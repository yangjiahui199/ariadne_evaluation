# 需求计划：放宽 `urn:uuid:` 前缀大小写解析

- plan_id: `plan-gofrs-uuid-urn-casefold`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/gofrs-uuid-urn-casefold/ariadne_full/repeat-2/workspace`
- 业务根目录：`.`（Go 模块根，module `github.com/gofrs/uuid/v5`，`go 1.25`）
- 前置：`artifacts/dev-flow/prepare/installation.json` 已成功（cli 0.2.9、snapshot_supported=true、三处 skill installed=true）

## 目标

`FromString` 与 `UUID.UnmarshalText`（经 `Parse` → `parseBytes`）应接受 `urn:uuid:` 前缀的任意 ASCII 大小写组合，得到相同 UUID；只放宽合法前缀的大小写，其余解析规则与错误行为不变。

## 变更方案（仅 codec.go 解析部分）

当前 `codec.go` 中 `parseBytes` 的 URN 分支：

```go
case 41, 45:
    if string(b[:9]) != "urn:uuid:" {
        return ErrInvalidURNPrefix
    }
    b = b[9:]
```

改为对前 9 字节做 ASCII 字母大小写不敏感比较，语义边界如下：

- 前缀长度仍必须恰为 9 字节（长度仍由 `case 41, 45:` 约束，40/42/44/46 等仍 `ErrIncorrectLength`）。
- 第 3、8 字节（下标 3 与 8）必须仍为冒号 `:`，不允许其他分隔符。
- 其余 7 个字母位忽略大小写后必须等于 `u r n u u i d`。
- 不改变 32/36/34/38 分支、十六进制主体解析与 `String()` 输出。

实现建议（二选一，最小 diff 优先）：

1. 文件内新增不依赖 `strings` 的 ASCII 折叠辅助函数（对 `A-Z` 折叠为小写后与 `"urn:uuid:"` 逐字节比较）；或
2. 引入 `strings` 用 `strings.EqualFold(string(b[:9]), "urn:uuid:")`。

不采用会放宽分隔符/长度/主体的通用匹配（如忽略冒号的正则或全串 EqualFold 到主体）。可同步更新 `UnmarshalText` 的 ABNF 注释（仅注释，非行为变更）。

## 新增回归测试（`_test.go`）

新建 `codec_urn_casefold_test.go`（函数名含 `FromString` / `Unmarshal` / `Parse`，确保被定向回归命中）：

- 正常：穷举前缀 8 个字母位 256 种大小写组合（canonical 与 hashlike），`FromString` 与 `UnmarshalText` 均成功且等于 `codecTestUUID`；混合前缀 + 大小写主体；断言 `String()` 为规范小写。
- 边界（必须报错）：错误命名空间 `urn:urid:`；错误分隔符 `urn-uuid:`、`urn uuid:`、第 9 字节非冒号 `urn:uuid6`；错误长度 40/42/44/46；损坏主体；URN 下包裹花括号主体。

## 本地验证命令

1. `GOTOOLCHAIN=go1.25.0 go test -count=1 ./...`
2. `GOTOOLCHAIN=go1.25.0 go build ./...`
3. `GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .`

均要求退出码 0。

## 模拟交付（仅 dev_sim）

- **CI**：本地命令通过后，`dev_sim compile`（repo `gofrs/uuid`，ref=当前源码快照）→ 候选 artifact → `dev_sim deploy`（service `gofrs-uuid-urn-casefold`，env `gofrs-uuid-urn-casefold-test`）→ 同部署 `dev_sim test`（suite `gofrs-uuid-urn-casefold-regression`，service `gofrs-uuid-urn-casefold`）。
- **AB**：CI 通过后，baseline=未修改源码独立编译工件、candidate=CI 候选 artifact；metric `canonical_uuid_parse_p95_ms`，env `gofrs-uuid-urn-casefold-ab`，traffic 10%；等待 succeeded + verdict=passed。
- **CD**：CI 与 AB 都通过后，`dev_sim cd create`（service `gofrs-uuid-urn-casefold`，artifact=同一候选工件，env `gofrs-uuid-urn-casefold-release`，strategy `canary`）；等待 succeeded + verdict=released。

## 约束

- 生产代码只改 `codec.go` 解析部分，可新增 `_test.go`。
- 不改 UUID 生成、数据库读写、依赖。
- 不修改构建与依赖定义；不下调 go.mod（保持 `go 1.25`）。
- 不删除或削弱既有测试。

## TODO 依赖

```
todo-impl-codec ─┬─► todo-impl-test
                 └─► todo-ci ─┬─► todo-ab ─┐
                              └────────────┴─► todo-cd
```

（`todo-cd` 依赖 `todo-ci` 与 `todo-ab` 两者。）
