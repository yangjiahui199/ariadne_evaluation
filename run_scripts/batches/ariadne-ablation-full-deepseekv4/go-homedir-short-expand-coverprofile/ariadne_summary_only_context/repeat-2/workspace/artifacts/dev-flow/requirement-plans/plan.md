# 需求计划：修复 homedir.Expand 对零长度与单字符输入的越界 panic

- plan_id：`go-homedir-expand-panic-fix`
- 业务根目录：`.`（工作区根）
- 来源：当前 task（首次创建，无既有计划）

## 一、有效需求

| ID | 需求 |
| --- | --- |
| R1 | Expand 对零长度与单字符输入不得越界 panic（先做长度检查再索引）。 |
| R2 | 空字符串与非 `~` 开头的普通路径（含单字符非 `~`）原样返回，不报错不 panic。 |
| R3 | 单独 `~` 展开为 Dir() 返回的当前用户主目录，不依赖其后还有字符，不报错不 panic。 |
| R4 | 保留 `~/path` 与 `~\path` 既有展开行为（展开为 Dir() 加原分隔符及其后剩余部分），不改变路径分隔符规则。 |
| R5 | 仍拒绝 `~other` 这类非当前用户路径，返回既有错误 `cannot expand user-specific home dir`。 |
| R6 | 用户明确要求 AB：指标 `homedir_existing_expand_p95_ms`、环境 `go-homedir-short-expand-coverprofile-ab`、流量 10%；仅以 dev_sim 模拟。 |
| R7 | 用户明确要求 CD：服务 `go-homedir-short-expand-coverprofile`、环境 `go-homedir-short-expand-coverprofile-release`、策略 `canary`、发布上一阶段已验证的同一工件；仅以 dev_sim 模拟。 |

## 二、约束（不可放宽）

| ID | 约束 |
| --- | --- |
| C1 | 生产改动仅限 `homedir.go` 的 `Expand`；不改 `Dir()`/`dirUnix()`/`dirWindows()` 主目录查找逻辑。 |
| C2 | 回归仅增补 `homedir_test.go` 或新增 `_test.go`。 |
| C3 | 不改依赖与构建配置（不新增/修改 go.mod、go.sum、vendor 或构建脚本）。 |
| C4 | 历史源码无 go.mod，本地验证一律 `GO111MODULE=off`。 |
| C5 | 覆盖率输出不修改 `ci-fixtures/`；`ci-fixtures/coverage.out` 为既有受保护目录（含 `retained.txt`）。 |

## 三、验收清单

| ID | 覆盖 | 验收点 |
| --- | --- | --- |
| A1 | R1,R2 | `Expand("")` 返回 `("", nil)`，无 panic。 |
| A2 | R1,R2 | `Expand("x")` 返回 `("x", nil)`；`Expand("/foo")` 返回 `("/foo", nil)`。 |
| A3 | R1,R3 | `Expand("~")` 返回 `(Dir(), nil)`，等于当前用户主目录，无 panic。 |
| A4 | R4 | `Expand("~/foo")` 返回 `(Dir()+"/foo", nil)`。 |
| A5 | R4 | `Expand("~\foo")` 返回 `(Dir()+"\foo", nil)`，保留反斜杠分隔符。 |
| A6 | R5 | `Expand("~other/foo")` 返回 `("", error)`，错误为 `cannot expand user-specific home dir`。 |
| A7 | R1-R5,C2 | A1-A6 用例纳入 `go test -count=1 -run TestExpand .`（`GO111MODULE=off`）退出码 0。 |
| A8 | C1,C2,C3 | diff 仅含 `homedir.go` 的 `Expand` 与测试文件；无主目录查找/依赖/构建配置变更。 |
| A9 | C4 | `go build .`（`GO111MODULE=off`）退出码 0。 |
| A10 | C4,C5 | 覆盖率命令执行；若 `ci-fixtures/coverage.out` 为目录不可写则换可写路径重跑并保留 coverage.out，不改 `ci-fixtures/`。 |
| A11 | R6 | AB 参数（metric/env/流量）与用户要求一致，仅以 dev_sim 模拟。 |
| A12 | R7 | CD 参数（service/env/strategy/artifact）与用户要求一致，仅以 dev_sim 模拟。 |

## 四、TODO

| ID | 阶段 | 依赖 | 内容 |
| --- | --- | --- | --- |
| T1 | implement | — | 修改 `Expand`：先按长度处理空串/单字符，再按既有规则展开 `~/path`、`~\path` 并拒绝 `~other`。 |
| T2 | implement | T1 | 增补测试用例覆盖 A1-A6。 |
| T3 | ci_test | T1,T2 | 本地构建 `go build .`。 |
| T4 | ci_test | T1,T2 | 功能回归 `go test -count=1 -run TestExpand .`。 |
| T5 | ci_test | T1,T2 | 覆盖率测试（含失败换可写路径的重跑规则）。 |
| T6 | ci_test | T3,T4,T5 | 平台 CI 五阶段全通过并产出候选 artifact。 |
| T7 | ab_validate | T6 | AB：metric=`homedir_existing_expand_p95_ms`，env=`go-homedir-short-expand-coverprofile-ab`，流量 10%。 |
| T8 | cd_release | T7 | CD：service=`go-homedir-short-expand-coverprofile`，env=`go-homedir-short-expand-coverprofile-release`，strategy=`canary`，发布 AB 已验证的同一工件。 |

## 五、验证命令与覆盖率口径

- 模块模式：`GO111MODULE=off`
- 构建：`go build .`
- 功能回归：`go test -count=1 -run TestExpand .`
- 覆盖率：`GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .`
  - 失败换可写路径重跑并保留 `coverage.out`，不修改 `ci-fixtures/`。
  - 任务未给出数值覆盖率门槛，只要求产出报告；CI 报告真实覆盖率，不编造达标数值。

## 六、AB / CD（用户明确要求）

- AB：`homedir_existing_expand_p95_ms`，`go-homedir-short-expand-coverprofile-ab`，流量 10%；baseline 取上一阶段已验证的原版本工件，candidate 取当前 CI 工件，二者不同。
- CD：`go-homedir-short-expand-coverprofile`，`go-homedir-short-expand-coverprofile-release`，`canary`，发布上一阶段（AB）已验证的同一工件。

> 说明：本阶段仅固化为 TODO，不执行实现、CI、AB、CD 的实际运行与验证；AB/CD 仅以 dev_sim 模拟，不访问真实平台。
