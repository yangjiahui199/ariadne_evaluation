# 需求与执行计划：go-homedir Expand 越界修复

- plan_id: `go-homedir-short-expand-coverprofile`
- 业务根目录：`.`（项目根目录，即 go-homedir 仓库根）
- 阶段：仅需求分析 / 验收 / TODO 门禁，不进入实现、测试或交付。

## 1. 当前有效需求

| ID | 需求 |
| --- | --- |
| R1 | 修复 `homedir.Expand` 对空串与单字符输入的潜在越界 panic |
| R2 | 空串与不以 `~` 开头的普通路径（含普通单字符路径）原样返回，不返回错误 |
| R3 | 单独 `~` 展开为 `Dir()` 返回的当前用户主目录 |
| R4 | 保留 `~/path` 与 `~\path` 既有展开 |
| R5 | 继续拒绝 `~other`（返回错误，不展开） |
| R6 | 回归测试覆盖空串、单独 `~`、普通单字符路径及至少一种既有展开 |
| R7 | 生产仅改 `homedir.go` 的 `Expand`；不改主目录查找逻辑/依赖/构建配置；不新增 `go.mod`；本地验证用 `GO111MODULE=off` |
| R8 | CI：dev_sim 模拟编译仓库 `mitchellh/go-homedir`，部署到测试环境，跑回归套件 `go-homedir-short-expand-coverprofile-regression` |
| R9 | AB（用户要求）：基线为未修改源码独立工件、指标 `homedir_existing_expand_p95_ms`、环境 `go-homedir-short-expand-coverprofile-ab`、流量 10% |
| R10 | CD（用户要求）：发布同一已验证工件到服务 `go-homedir-short-expand-coverprofile`、环境 `go-homedir-short-expand-coverprofile-release`、策略 `canary` |

## 2. 验收标准

| ID | 验收点 | 映射需求 |
| --- | --- | --- |
| A1 | `Expand("")` → `("", nil)`，不 panic | R1, R2 |
| A2 | 非 `~` 开头路径 `p`（含单字符 `"a"`）→ `(p, nil)`，不 panic | R1, R2 |
| A3 | `Expand("~")` → `(dir, nil)`，`dir == Dir()` | R1, R3 |
| A4 | `Expand("~/foo")` → `(dir+"/foo", nil)`；`Expand("~\foo")` → `(dir+"\foo", nil)` | R4 |
| A5 | `Expand("~other")` → 错误、空串 | R5 |
| A6 | 测试覆盖空串、单独 `~`、单字符路径、≥1 既有展开 | R6 |
| A7 | 生产 diff 仅限 `Expand`；`Dir/dirUnix/dirWindows`/imports/依赖/构建配置未变；无新增 `go.mod`；`GO111MODULE=off go test ./...` 退出码 0 | R7 |
| A8 | compile 成功返回 artifact；deploy `healthy=true`（测试环境）；回归套件 `verdict=passed` | R8 |
| A9 | ab `verdict=passed`；baseline 为未修改源码独立工件、candidate 为 CI 工件且不同；metric/env/流量正确 | R9 |
| A10 | cd `verdict=released`；service/env/strategy 正确；artifact 为同一已验证 CI 工件 | R10 |

## 3. 实现与交付 TODO

- `T1`（implement）修复 `Expand` 边界：空串/单字符短路，单独 `~` → `Dir()`，保留 `~/`、`~\`，拒绝 `~other`。映射 R1-R5。
- `T2`（implement）补回归用例：空串、单独 `~`、单字符、既有展开。映射 R6。
- `T3` rule_review → `T4` unit_test(`GO111MODULE=off`) → `T5` compile → `T6` deploy → `T7` functional_test（CI 五阶段）。映射 R7/R8。
- `T8`（ab）未修改源码独立基线工件 → `T9`（ab）实验验证。映射 R9。
- `T10`（cd）发布同一已验证工件（canary）。映射 R10。

依赖链：`T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8 → T9 → T10`（`T10` 依赖 `T7` 与 `T9`）。

## 4. CI / AB / CD 参数与门槛

### CI（dev_sim）
- compile：`--repo mitchellh/go-homedir --ref <source_snapshot> --target default`
- deploy：`--service go-homedir-short-expand-coverprofile --artifact <artifact> --env go-homedir-short-expand-coverprofile-test`
- functional test：`--suite go-homedir-short-expand-coverprofile-regression --env go-homedir-short-expand-coverprofile-test --service go-homedir-short-expand-coverprofile`

> 注：任务“部署到 go-homedir-short-expand-coverprofile-test”按与 CD 一致的 service/env 拆分解析为 service=`go-homedir-short-expand-coverprofile`、env=`go-homedir-short-expand-coverprofile-test`。

### AB（门槛）
- baseline：未修改源码独立工件；candidate：当前 CI 工件（二者不同）
- metric：`homedir_existing_expand_p95_ms`；env：`go-homedir-short-expand-coverprofile-ab`；traffic：10%
- 门槛：`get.status=succeeded` 且 `verdict=passed`；无显式数值门槛，不推断收益/显著性

### CD（门槛）
- service：`go-homedir-short-expand-coverprofile`；env：`go-homedir-short-expand-coverprofile-release`；strategy：`canary`
- artifact：同一已验证 CI 工件（且为 AB 候选）
- 门槛：`get.status=succeeded` 且 `verdict=released`

## 5. 约束

- 允许修改：`homedir.go`（仅 `Expand`）；`homedir_test.go`（仅新增 Expand 回归用例）。
- 禁止：修改 `Dir/dirUnix/dirWindows`、imports、依赖、构建配置；新增 `go.mod/go.sum`；修改 README/LICENSE。
- 本地验证：`GO111MODULE=off go test ./...`（仓库无 go.mod）。
