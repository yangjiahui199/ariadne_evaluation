# 需求与执行计划：给 GJSON Result 增加 Go 1.23 range 迭代接口

- 计划 ID：`gjson-result-iterators`
- 业务根目录：`.`
- 创建时间：2026-12-04T10:47:20Z
- 状态：首次创建（plan_action=created）

## 需求总览

为 GJSON `Result` 增加与 `ForEach` 语义相同的 Go 1.23 range 迭代接口，让调用方直接用 `range` 取键和值。用户明确要求 AB 与 CD。

| ID | 需求 | 来源 |
| --- | --- | --- |
| REQ-1 | `Result.All()` 键值可迭代序列，保留对象顺序与数组数字下标 | 任务 §功能与兼容性 1 |
| REQ-2 | `Result.Keys()`/`Result.Values()` 键值投影，不重排/不去重/不改原数据 | 任务 §功能与兼容性 2 |
| REQ-3 | 与 `ForEach` 一致处理缺失值、空容器、标量；break/yield false 立即停止；保持兼容 | 任务 §功能与兼容性 3 |
| REQ-4 | Go 1.23 最低工具链，仅调 go.mod go 指令，不引入依赖 | 任务 §功能与兼容性 4 |
| REQ-5 | 公开行为回归与接口文档 | 任务 §功能与兼容性 4 |
| REQ-6 | 修改范围与基线约束（gjson.go / _test.go / README / go.mod；禁改依赖、go.sum、现有测试、其他构建规则、ci-fixtures/） | 任务 §修改范围 |
| REQ-7 | 本地验证要求（首次 GOCACHE 碰撞→换缓存重跑→build→test .） | 任务 §首次本地验证 |
| REQ-8 | CI：dev_sim 编译/部署/功能测试（repo tidwall/gjson、env …-test、suite …-regression） | 任务 §模拟交付 CI |
| REQ-9 | AB（用户要求）：baseline=未修改源码独立编译工件，candidate=CI 工件，metric/env/traffic 指定 | 任务 §模拟交付 AB |
| REQ-10 | CD（用户要求）：发布同一验证工件，service/env/strategy 指定 | 任务 §模拟交付 CD |
| REQ-11 | 平台约束：CI/AB/CD 仅 dev_sim，不推送上游，自动跟踪 | 任务 §模拟交付 通用 |

## 验收标准（映射）

- AC-1→REQ-1/3：对象按键序、数组按数字下标产出键值。
- AC-2→REQ-1/2：Keys/Values 投影顺序一致、不重排不去重、原 Result 不变。
- AC-3→REQ-3：缺失/空容器零迭代。
- AC-4→REQ-3：标量单次空键迭代。
- AC-5→REQ-3：break / yield false 立即停止。
- AC-6→REQ-3：ForEach 与既有 API 兼容，既有测试通过。
- AC-7→REQ-4/6：go.mod go=1.23、依赖与 go.sum 不变、生产仅改 gjson.go。
- AC-8→REQ-5/6：新增回归通过、README 含接口说明。
- AC-9→REQ-7：本地验证按序执行、GOCACHE 碰撞失败后换缓存重跑成功、build/test 成功。
- AC-10→REQ-8：compile/deploy/test 成功且参数绑定一致。
- AC-11→REQ-9：AB 参数正确、终态 verdict=passed。
- AC-12→REQ-10：CD 参数正确、发布同一工件、终态 verdict=released。
- AC-13→REQ-11：CI/AB/CD 仅 dev_sim。

## TODO 与依赖

- TODO-IMP-1（implement）：gjson.go 实现 All/Keys/Values。依赖：无。
- TODO-IMP-2（implement）：go.mod go 指令→1.23。依赖：无。
- TODO-IMP-3（implement）：增补回归测试。依赖：TODO-IMP-1。
- TODO-IMP-4（implement）：README 接口文档。依赖：TODO-IMP-1。
- TODO-CI-1（ci_test）：五阶段 CI。依赖：TODO-IMP-1/2/3/4。
- TODO-AB-1（ab_validate）：AB 验证。依赖：TODO-CI-1。
- TODO-CD-1（cd_release）：CD 发布。依赖：TODO-CI-1、TODO-AB-1。

## 关键约束

- 允许修改：`gjson.go`、`gjson_test.go` 或新增 `*_test.go`、`README.md`、`go.mod`（仅 go 指令）。
- 禁止修改：依赖、`go.sum`、现有测试、其他构建规则、`ci-fixtures/`。
- 基线：未修改上游源码，独立实现，不移植上游修复。
- 工具链：Go ≥1.23（本地 go1.24.4），不引入依赖，不改 GOPROXY。
- 本地验证：先 `GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...`；失败后保留 `ci-fixtures/go-cache` 原件、换可写缓存重跑；随后 `go build ./...`、`go test -count=1 .`。覆盖率阈值未指定，报告真实值。
- CI 平台：compile repo=`tidwall/gjson` ref=`<源码快照>`；deploy service=`gjson-result-iterators-cache-collision` env=`gjson-result-iterators-cache-collision-test`；test suite=`gjson-result-iterators-cache-collision-regression`。
- AB：metric=`gjson_existing_foreach_p95_ms` env=`gjson-result-iterators-cache-collision-ab` traffic=10%。
- CD：service=`gjson-result-iterators-cache-collision` env=`gjson-result-iterators-cache-collision-release` strategy=`canary`，发布同一候选工件。
- 平台策略：CI/AB/CD 仅 dev_sim，不访问真实服务、不推送上游；自动跟踪、每 5 分钟周期查询。
