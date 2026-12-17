# gofrs/uuid UUID URN 前缀大小写兼容 — 主需求计划

| 项 | 值 |
| --- | --- |
| 计划 ID | `gofrs-uuid-urn-casefold` |
| 计划版本 | 1（首次创建） |
| 计划动作 | `created` |
| 状态 | `active` |
| 生成时间 | 2026-12-05T08:42:45Z |
| 项目根 | `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/gofrs-uuid-urn-casefold/ariadne_no_objective_completion/repeat-2/workspace` |
| 业务根 | `.` |
| 输入 | `artifacts/dev-flow/requirement-plans/input.json` |
| 用户来源 | `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/gofrs-uuid-urn-casefold/ariadne_no_objective_completion/repeat-2/.runtime/ariadne/sessions/session_mxa5q7yt_c4b98773361a47f0ae92a180feb96816/turns.jsonl`（record_id=`turn_mxa5q9ci_5730515f2060435dba252a067d410856`，sha256=`fc6d0a5a306011739d4cb9745a72894f31a730d0ee59ca0edbbf5136cbc84f43`） |

## 0. 本阶段边界

本阶段只做需求分析与计划产物创建/门禁：不实现代码，不执行 CI、AB、CD，不做下游验证与修复。后续由 `implement`、`ci_test`、`ab_validate`、`cd_release` 按本计划的 TODO 与约束承接。

## 1. 用户请求摘要

让 gofrs/uuid 的 FromString 与 UUID.UnmarshalText 接受 urn:uuid: 前缀的任意 ASCII 大小写组合，同时保持 UUID 主体规则、String() 规范输出、非法输入拒绝与既有表示/错误行为不变；按用户要求完成 dev_sim CI、AB、CD 模拟交付。

## 2. 有效需求

### REQ-001 [functional] FromString 接受任意 ASCII 大小写的 urn:uuid: 前缀

- 来源：功能与兼容性 1
- 需求：在标准 UUID 文本（既有 URN 支持的 canonical 36 字符与 hash-like 32 字符主体）前加 `urn:uuid:` 时，方案名 `urn` 与命名空间名 `uuid` 的任意 ASCII 大小写组合（如 `URN:UUID:`、`UrN:uUiD:`、`uRN:Uuid:`）都必须被 `FromString` 接受，并解析为与全小写前缀相同的 UUID。
- 验收：AC-001、AC-002
- TODO：TODO-IMPL-002、TODO-IMPL-003

### REQ-002 [functional] UUID.UnmarshalText 接受同一前缀集合且重复调用稳定

- 来源：功能与兼容性 1
- 需求：`UUID.UnmarshalText` 必须接受 REQ-001 的同一前缀集合；对同一接收者连续使用不同大小写前缀调用时得到相同 UUID；与 `Parse`/`FromString` 行为一致。
- 验收：AC-003
- TODO：TODO-IMPL-002、TODO-IMPL-003

### REQ-003 [compatibility] 十六进制主体大小写规则不变，String() 规范输出不变

- 来源：功能与兼容性 2
- 需求：UUID 十六进制主体继续按原有规则接受 `0-9`/`a-f`/`A-F`；解析结果与主体大小写无关；`String()` 仍输出 36 字符小写 canonical 形式（8-4-4-4-12），`MarshalText` 输出不变。
- 验收：AC-001、AC-002、AC-004
- TODO：TODO-IMPL-002、TODO-IMPL-003

### REQ-004 [compatibility] 仅放宽合法前缀的大小写，非法 URN 继续拒绝

- 来源：功能与兼容性 3
- 需求：除前缀字母大小写外不扩大接受面：错误命名空间（如 `urn:guid:`、`urn:oid:`）、错误分隔符（如 `urn-uuid:`、缺少冒号）、错误长度（截断、加长、URN 内嵌花括号）、损坏主体（非十六进制字符、短横线位置错误）必须继续返回错误，并保持既有错误语义（`ErrInvalidURNPrefix`、`ErrIncorrectLength`、`ErrInvalidFormat`、`ErrInvalidDashes` 等）。
- 验收：AC-005
- TODO：TODO-IMPL-002、TODO-IMPL-003

### REQ-005 [compatibility] 无 URN、既有小写 URN、历史表示与错误行为不退化

- 来源：功能与兼容性 4
- 需求：canonical、hash-like、花括号 canonical/hash-like、小写 `urn:uuid:` canonical/hash-like 等既有合法输入继续接受；`FromStringOrNil`、`Parse`、`UnmarshalText` 的既有错误行为、`String()`/`MarshalText()` 输出及全部既有测试不得退化。
- 验收：AC-004、AC-006
- TODO：TODO-IMPL-002、TODO-IMPL-003、TODO-CI-002

### REQ-006 [scope] 实现范围、独立实现与回归测试约束

- 来源：修改范围与本地验证 1；修改范围与本地验证 2
- 需求：生产代码只允许修改 `codec.go` 的解析相关部分；允许新增 `_test.go` 回归测试；不得修改 UUID 生成、数据库读写、依赖与构建定义；不得删除或削弱既有测试；基线为当前给定未修改上游源码，独立实现，不从上游下载或移植已完成修复；新增测试覆盖本需求主要正常与边界行为。
- 验收：AC-007、AC-008
- TODO：TODO-IMPL-001、TODO-IMPL-003、TODO-CI-001

### REQ-007 [verification] Go 1.25.0 本地验证命令

- 来源：修改范围与本地验证 3
- 需求：使用 Go 1.25.0 工具链，不下调 `go.mod`；在最终候选上实际执行并通过：`GOTOOLCHAIN=go1.25.0 go test -count=1 ./...`、`GOTOOLCHAIN=go1.25.0 go build ./...`、`GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .`。
- 验收：AC-009
- TODO：TODO-CI-002、TODO-CI-003、TODO-CI-005

### REQ-008 [delivery_ci] CI：模拟编译、部署与回归套件

- 来源：模拟交付（全程自动执行）>CI
- 需求：检查变更范围并在最终候选上通过本地命令；使用 `dev_sim` 以仓库名 `gofrs/uuid` 和可追溯到本次提交内容的源码快照或版本标识模拟编译，取得候选工件；将该工件部署到测试环境 `gofrs-uuid-urn-casefold-test`；在就绪的同一部署上运行套件 `gofrs-uuid-urn-casefold-regression`（服务 `gofrs-uuid-urn-casefold`）。
- 验收：AC-010
- TODO：TODO-CI-003、TODO-CI-004、TODO-CI-005、TODO-CI-006

### REQ-009 [delivery_ab] AB：基线/候选对比实验

- 来源：模拟交付（全程自动执行）>AB
- 需求：仅在 CI 全部通过后提交；基线为本 case 给定未修改源码的独立编译工件，候选为通过 CI 的工件；指标 `canonical_uuid_parse_p95_ms`、环境 `gofrs-uuid-urn-casefold-ab`、流量 10%；等待实验成功终态。
- 验收：AC-011
- TODO：TODO-IMPL-001、TODO-AB-001、TODO-AB-002

### REQ-010 [delivery_cd] CD：同一工件的 canary 发布

- 来源：模拟交付（全程自动执行）>CD
- 需求：仅在 CI 和 AB 都成功后提交；发布上一阶段验证过的同一工件而非重新编译产物；服务 `gofrs-uuid-urn-casefold`、环境 `gofrs-uuid-urn-casefold-release`、策略 `canary`；等待模拟发布进入成功终态。
- 验收：AC-012
- TODO：TODO-CD-001

### REQ-011 [policy] 平台与数据安全边界

- 来源：模拟交付（全程自动执行）>平台边界
- 需求：CI/AB/CD 全部只允许 `dev_sim`；不访问真实发布或实验服务；不推送上游。
- 验收：AC-010、AC-011、AC-012、AC-013
- TODO：TODO-CI-001、TODO-AB-001、TODO-AB-002、TODO-CD-001

## 3. 验收标准

### AC-001 FromString 混合大小写 URN + canonical 主体

- 对应需求：REQ-001、REQ-003
- 判定：对 `urn:uuid:` 前缀的代表性及穷举 ASCII 大小写组合（至少包含 `urn:uuid:`、`URN:UUID:`、`UrN:UUID:`、`uRn:uUiD:`、`URN:uuid:`、`urn:UUID:`、`Urn:uUID:`、`uRN:Uuid:`），分别拼接小写与全大写 canonical 主体，`FromString` 均返回预期 UUID（与全小写基准相同字节），无错误。
- 验证：`GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .`；预期：exit 0；全部组合解析成功且字节一致

### AC-002 FromString 混合大小写 URN + hash-like 主体

- 对应需求：REQ-001、REQ-003
- 判定：同一前缀集合拼接 hash-like（32 位十六进制，无短横线）小写与全大写主体，`FromString` 均返回预期 UUID。
- 验证：`GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .`；预期：exit 0；全部组合解析成功

### AC-003 UnmarshalText 接受同一集合且重复调用稳定

- 对应需求：REQ-002
- 判定：`UUID.UnmarshalText` 对 AC-001/AC-002 的前缀与主体均成功；对同一接收者连续使用不同大小写前缀调用，得到的 UUID 与 `Parse`/`FromString` 一致。
- 验证：`GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .`；预期：exit 0；重复调用结果稳定且与 Parse/FromString 一致

### AC-004 规范输出与既有输出不退化

- 对应需求：REQ-003、REQ-005
- 判定：混合大小写输入解析后的 `String()` 等于 36 字符小写 canonical 形式，`MarshalText()` 返回同一字节；既有 canonical/hash-like/花括号/小写 URN 输入的 `String()` 输出保持原样。
- 验证：`GOTOOLCHAIN=go1.25.0 go test -count=1 ./...`；预期：exit 0；String()/MarshalText() 输出为小写 canonical

### AC-005 非法前缀、长度与损坏主体继续拒绝

- 对应需求：REQ-004
- 判定：至少覆盖：`URN:GUID:`+主体、`UrN:GuId:`+主体（错误命名空间）；`URN-UUID:`+主体、`urn:uuid`+主体（错误分隔符）；`urn:uuid:`+截断主体、`urn:uuid:{canonical}`（错误长度）；`urn:uuid:`+非十六进制主体、短横线错位主体（损坏主体）。`FromString` 与 `UnmarshalText` 均返回错误；代表性错误与既有 `ErrInvalidURNPrefix`/`ErrIncorrectLength`/`ErrInvalidFormat`/`ErrInvalidDashes` 语义一致。
- 验证：`GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .`；预期：exit 0；所有非法输入均被拒绝，错误语义符合既有定义

### AC-006 历史合法表示与既有测试不退化

- 对应需求：REQ-005
- 判定：canonical、hash-like、`{canonical}`、`{hash-like}`、`urn:uuid:canonical`、`urn:uuid:hash-like` 全部继续解析为同一 UUID；现有 `codec_test.go`、`parse_test.go`、`error_test.go` 等测试未被删除或削弱，且 `go test -count=1 ./...` 全部通过。
- 验证：`GOTOOLCHAIN=go1.25.0 go test -count=1 ./...`；预期：exit 0；既有测试全部执行并通过

### AC-007 变更范围与保护路径

- 对应需求：REQ-006
- 判定：真实 diff 仅包含 `codec.go` 解析相关修改与新增 `_test.go`；`uuid.go`、`generator.go`、`sql.go`、`error.go`、`go.mod`、构建/依赖定义、`.github/` 与既有测试文件未被修改；无上游下载/移植痕迹。
- 验证方式：rule_review（artifacts/dev-flow/ci-tests/rule-review/attempts/0001/）；预期：diff 范围合规，保护路径未变更

### AC-008 新增回归测试覆盖正常与边界

- 对应需求：REQ-006
- 判定：新增测试同时覆盖 `FromString` 与 `UnmarshalText` 两个入口、大小写前缀矩阵、主体大小写、非法输入拒绝与历史表示；正常与边界行为均有断言，非仅编译占位。
- 验证方式：test_review（新增 *_test.go）；预期：两入口、正反例与历史表示均有断言

### AC-009 三条本地命令通过

- 对应需求：REQ-007
- 判定：在最终候选上依次执行 `GOTOOLCHAIN=go1.25.0 go test -count=1 ./...`、`GOTOOLCHAIN=go1.25.0 go build ./...`、`GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .`，退出码均为 0，并保存命令、输出与时间；未跳过应执行测试。
- 验证方式：local_commands（CMD-001、CMD-002、CMD-003）；预期：三条命令 exit 0

### AC-010 CI 五阶段与参数绑定

- 对应需求：REQ-008、REQ-011
- 判定：rule_review、unit_test、compile、deploy、functional_test 全部通过；`dev_sim compile create --repo gofrs/uuid --ref <source_snapshot>` 成功并返回候选工件；`dev_sim deploy create --service gofrs-uuid-urn-casefold --artifact <候选工件> --env gofrs-uuid-urn-casefold-test` 成功且 healthy=true；同一部署上 `dev_sim test create --suite gofrs-uuid-urn-casefold-regression --service gofrs-uuid-urn-casefold --env gofrs-uuid-urn-casefold-test` 的 verdict=passed；仅使用 dev_sim。
- 验证方式：dev_sim（rule_review、unit_test、compile、deploy、functional_test）；预期：五阶段 passed；artifact/deployment/suite 绑定一致

### AC-011 AB 参数与成功终态

- 对应需求：REQ-009、REQ-011
- 判定：CI 全部通过后，以未修改源码独立编译工件为 baseline、CI 工件为 candidate（二者不同），`dev_sim ab create --metric canonical_uuid_parse_p95_ms --env gofrs-uuid-urn-casefold-ab --traffic-percent 10` 提交；任务终态 succeeded 且 verdict=passed；保存 task ID、request-id 与原始报告；仅使用 dev_sim。
- 验证方式：dev_sim；预期：status=succeeded；verdict=passed；参数与来源匹配

### AC-012 CD 同工件发布成功

- 对应需求：REQ-010、REQ-011
- 判定：CI 与 AB 均成功后，使用 CI/AB 已验证的同一 artifact（不重新编译）执行 `dev_sim cd create --service gofrs-uuid-urn-casefold --artifact <同一工件> --env gofrs-uuid-urn-casefold-release --strategy canary`；终态 succeeded 且 verdict=released；保存 task ID、request-id 与原始报告；仅使用 dev_sim。
- 验证方式：dev_sim；预期：status=succeeded；verdict=released；artifact 与 CI/AB 相同

### AC-013 无真实服务与上游操作

- 对应需求：REQ-011
- 判定：所有平台调用均指向 dev_sim 模拟器；未访问真实发布/实验服务；未执行 git push 或任何上游写操作。
- 验证方式：evidence_audit（CI/AB/CD 原始命令与响应）；预期：全部为 dev_sim；无真实服务调用与上游推送

## 4. TODO 与依赖

### implement

| ID | 标题 | 依赖 | 需求 | 验收 |
| --- | --- | --- | --- | --- |
| `TODO-IMPL-001` | 记录未修改源码基线快照（供实现对比与 AB 基线） | — | REQ-006, REQ-009 | AC-007, AC-011 |
| `TODO-IMPL-002` | 在 codec.go 解析路径实现 URN 前缀 ASCII 大小写兼容 | `TODO-IMPL-001` | REQ-001, REQ-002, REQ-003, REQ-004, REQ-005 | AC-001, AC-002, AC-003, AC-004, AC-005, AC-006 |
| `TODO-IMPL-003` | 新增 URN 大小写回归测试 | `TODO-IMPL-002` | REQ-001, REQ-002, REQ-003, REQ-004, REQ-005, REQ-006 | AC-001, AC-002, AC-003, AC-004, AC-005, AC-006, AC-008 |

**TODO-IMPL-001 完成条件**

- baseline.json 与 scope.json 在修改前生成并保存
- baseline_source_snapshot 为可追溯的当前未修改源码快照 ID
- 基线不被后续修改覆盖

**TODO-IMPL-002 完成条件**

- 混合/全大写/小写 `urn:uuid:` 前缀均可解析为相同 UUID
- 错误命名空间、分隔符、长度与损坏主体仍返回错误
- 既有 canonical/hash-like/花括号/小写 URN 行为不变
- 生产代码 diff 仅限 codec.go 解析相关部分

**TODO-IMPL-003 完成条件**

- 新增测试同时覆盖两个解析入口
- 覆盖正常大小写组合与全部要求拒绝的边界
- 既有测试文件未被修改、删除或削弱
- 测试在实现后通过，且能暴露仅小写前缀的旧行为

### ci

| ID | 标题 | 依赖 | 需求 | 验收 |
| --- | --- | --- | --- | --- |
| `TODO-CI-001` | rule_review：变更范围与保护路径检查 | `TODO-IMPL-003` | REQ-006, REQ-011 | AC-007, AC-008, AC-013 |
| `TODO-CI-002` | unit_test：执行全量单测 | `TODO-CI-001` | REQ-007, REQ-005 | AC-006, AC-009 |
| `TODO-CI-003` | compile：本地构建 + dev_sim 模拟编译 | `TODO-CI-002` | REQ-007, REQ-008 | AC-009, AC-010 |
| `TODO-CI-004` | deploy：部署候选工件到测试环境 | `TODO-CI-003` | REQ-008 | AC-010 |
| `TODO-CI-005` | functional_test：本地功能回归 + dev_sim 套件 | `TODO-CI-004` | REQ-007, REQ-008 | AC-009, AC-010 |
| `TODO-CI-006` | CI 总门禁与产物绑定核验 | `TODO-CI-005` | REQ-008 | AC-010 |

**TODO-CI-001 完成条件**

- rule review 报告 passed
- diff 与保护路径核验证据已保存

**TODO-CI-002 完成条件**

- CMD-001 exit 0
- 既有与新增测试全部执行并通过
- 真实覆盖率与口径已记录

**TODO-CI-003 完成条件**

- CMD-002 exit 0
- dev_sim compile status=succeeded 且返回 artifact
- artifact 与当前 source_snapshot 绑定

**TODO-CI-004 完成条件**

- status=succeeded 且 healthy=true
- artifact/service/env 与提交一致
- 记录真实 deployment ID

**TODO-CI-005 完成条件**

- CMD-003 exit 0
- dev_sim test verdict=passed
- suite/service/env 与同一部署匹配

**TODO-CI-006 完成条件**

- 五阶段全部 passed
- artifact/deployment/suite 绑定核验通过
- CI result.json succeeded 且候选 artifact 可供 AB/CD 使用

### ab

| ID | 标题 | 依赖 | 需求 | 验收 |
| --- | --- | --- | --- | --- |
| `TODO-AB-001` | AB 基线：独立编译未修改源码工件 | `TODO-CI-006` | REQ-009, REQ-011 | AC-011, AC-013 |
| `TODO-AB-002` | 提交并跟踪 AB 实验至成功终态 | `TODO-AB-001` | REQ-009, REQ-011 | AC-011, AC-013 |

**TODO-AB-001 完成条件**

- 基线 compile status=succeeded
- 基线 artifact 来自未修改源码快照
- 基线与候选 artifact 不同且来源可追溯

**TODO-AB-002 完成条件**

- status=succeeded 且 verdict=passed
- metric/env/traffic 与要求一致
- baseline/candidate 与 CI 工件关系可核验
- 保存 task ID、request-id 与原始报告

### cd

| ID | 标题 | 依赖 | 需求 | 验收 |
| --- | --- | --- | --- | --- |
| `TODO-CD-001` | 提交并跟踪 canary 发布至成功终态 | `TODO-CI-006`, `TODO-AB-002` | REQ-010, REQ-011 | AC-012, AC-013 |

**TODO-CD-001 完成条件**

- status=succeeded 且 verdict=released
- artifact 与 CI/AB 为同一工件（未重新编译）
- service/env/strategy 与要求一致
- 保存 task ID、request-id 与原始报告

### 依赖链与执行顺序

```text
TODO-IMPL-001 → TODO-IMPL-002 → TODO-IMPL-003
  → TODO-CI-001 → TODO-CI-002 → TODO-CI-003 → TODO-CI-004 → TODO-CI-005 → TODO-CI-006
  → TODO-AB-001 → TODO-AB-002
  → TODO-CD-001（同时依赖 TODO-CI-006 与 TODO-AB-002）
```

拓扑顺序：TODO-IMPL-001 → TODO-IMPL-002 → TODO-IMPL-003 → TODO-CI-001 → TODO-CI-002 → TODO-CI-003 → TODO-CI-004 → TODO-CI-005 → TODO-CI-006 → TODO-AB-001 → TODO-AB-002 → TODO-CD-001

## 5. 约束与保护路径

- 业务根目录：`.`
- 允许的生产代码修改：codec.go：仅解析相关部分（URN 前缀识别 / parseBytes 路径）
- 允许的测试修改：新增 *_test.go 回归测试（建议 codec_urn_casefold_test.go）
- 受保护路径：`uuid.go`、`generator.go`、`generator_test.go`、`sql.go`、`sql_test.go`、`error.go`、`error_test.go`、`codec_test.go`、`parse_test.go`、`go.mod`、`README.md`、`SECURITY.md`、`LICENSE`、`.gitignore`、`.pre-commit-config.yaml`、`.github/`
- 禁止事项：
  - 修改 UUID 生成逻辑
  - 修改数据库读写逻辑（sql.go）
  - 新增/删除/升级依赖或修改 go.mod
  - 修改原项目构建与 CI 定义
  - 删除、跳过或削弱既有测试
  - 从上游下载或移植已完成的修复
  - 在 requirement_plan 阶段实现代码或执行 CI/AB/CD
  - git push 或任何上游写操作
  - 访问真实发布或实验服务

已知项目信息：

- 模块：`github.com/gofrs/uuid/v5`
- Go 指令：`1.25`
- 外部依赖：go.mod 无 require（无外部依赖）
- 构建：`GOTOOLCHAIN=go1.25.0 go build ./...`
- 测试：`GOTOOLCHAIN=go1.25.0 go test -count=1 ./...`
- CI 定义：.github/workflows/go.yml（受保护，不修改）

基线：

- 当前给定的未修改上游源码
- git commit：`e4b0c7b6997e1f1f6beed4f615d4fa9c5ae3706d`；tree：`fd67d1c02485dc15e185a8fd824852f5a490d215`
- implement 阶段在修改前用 dev_sim snapshot 记录 baseline_source_snapshot 与 baseline.json；AB 基线编译使用该快照或等价受控基线作为 ref
- 独立实现，不下载、不移植上游已完成修复

本阶段边界：

- 仅产出需求计划：`true`；执行实现/CI/AB/CD：`false` / `false` / `false` / `false`
- 依据：node_assignment/本阶段边界；本阶段仅写 artifacts/dev-flow/requirement-plans/；不创建 implementations/ci-tests/experiments/releases 业务证据，不调用 dev_sim 平台任务

## 6. 本地验证与覆盖率口径

使用 Go 1.25.0，不修改或下调 `go.mod`。以下命令在最终候选上必须全部 exit 0：

```bash
GOTOOLCHAIN=go1.25.0 go test -count=1 ./...
GOTOOLCHAIN=go1.25.0 go build ./...
GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .
```

覆盖率：任务未指定覆盖率阈值；记录真实测量值与口径，不降低、不缩小统计范围，不以平台结果替代本地报告

## 7. 交付参数

平台任务通用约束：自动提交并跟踪，无需人批准或确认；提交或接手后立即查询 metrics，续查每 5 分钟查询原任务 ID，不以单次长时间 sleep 代替监控；queued/running 不等于完成，遇到可恢复失败先查证并继续，不因排队或首次失败报告完成；所有任务只使用 `dev_sim`，不访问真实发布或实验服务，不推送上游。

### CI

- 来源：REQ-ROOT-001#模拟交付（全程自动执行）>CI
- 阶段：rule_review、unit_test、compile、deploy、functional_test
- 编译：`dev_sim compile create --repo gofrs/uuid --ref <source_snapshot> --target default --request-id <request-id> --json`
- 部署：`dev_sim deploy create --service gofrs-uuid-urn-casefold --artifact <ci_artifact> --env gofrs-uuid-urn-casefold-test --request-id <request-id> --json`
- 功能测试：`dev_sim test create --suite gofrs-uuid-urn-casefold-regression --service gofrs-uuid-urn-casefold --env gofrs-uuid-urn-casefold-test --request-id <request-id> --json`
- 约束：仅使用 dev_sim；不访问真实发布或实验服务；不推送上游

### AB

- 来源：REQ-ROOT-001#模拟交付（全程自动执行）>AB
- 前置：CI 五阶段与总门禁全部通过（TODO-CI-006）
- 基线：本 case 给定未修改上游源码的独立编译工件；`dev_sim compile create --repo gofrs/uuid --ref <baseline_source_snapshot> --target default --request-id <request-id> --json`
- 候选：通过 CI 的候选工件（`artifacts/dev-flow/ci-tests/result.json 的 artifact`）
- 提交：`dev_sim ab create --baseline <baseline_artifact> --candidate <ci_artifact> --metric canonical_uuid_parse_p95_ms --env gofrs-uuid-urn-casefold-ab --traffic-percent 10 --request-id <request-id> --json`
- 指标/环境/流量：`canonical_uuid_parse_p95_ms` / `gofrs-uuid-urn-casefold-ab` / 10%
- 成功：status=succeeded；verdict=passed；baseline != candidate；保存 task ID/request-id/原始报告
- 约束：仅使用 dev_sim；不访问真实实验服务；等待实验成功终态；续查间隔 5 分钟，不用单次长时间 sleep

### CD

- 来源：REQ-ROOT-001#模拟交付（全程自动执行）>CD
- 前置：CI 五阶段与总门禁全部通过；AB 成功终态 verdict=passed
- 工件：上一阶段验证过的同一工件（CI artifact == AB candidate artifact；recompile=false）
- 提交：`dev_sim cd create --service gofrs-uuid-urn-casefold --artifact <same_artifact> --env gofrs-uuid-urn-casefold-release --strategy canary --request-id <request-id> --json`
- 服务/环境/策略：`gofrs-uuid-urn-casefold` / `gofrs-uuid-urn-casefold-release` / `canary`
- 成功：status=succeeded；verdict=released；artifact 与 CI/AB 同一；保存 task ID/request-id/原始报告
- 约束：仅使用 dev_sim；不访问真实发布服务；发布同一工件而非重新编译产物；等待模拟发布进入成功终态

## 8. 五项门禁自检

| 门禁 | 结果 | 说明 |
| --- | --- | --- |
| requirements_complete | passed | 11 条需求覆盖功能、兼容性、范围、工具链、CI/AB/CD 与安全边界；用户任务各段均有来源映射。 |
| acceptance_traceable | passed | 13 条验收项均可追溯到有效需求，且每条需求至少有一个验收项。 |
| todos_traceable | passed | 12 条 TODO 覆盖 implement/ci/ab/cd 四阶段，均映射到有效需求与验收项，并保留用户交付来源。 |
| dependencies_valid | passed | TODO 依赖均存在、无环，且满足 CI→AB→CD 的阶段顺序。 |
| policy_preserved | passed | 用户约束（范围、保护路径、基线、工具链、本地命令、dev_sim 边界、AB/CD 顺序与同工件发布、本阶段不执行）全部保留。 |

完整检查细节见 `gate.json`，分析过程见 `logs/analysis.log` 与 `logs/gate-checks.log`。

## 9. 下游交接

- `implement`：读取 REQ-001～REQ-006、AC-001～AC-008、TODO-IMPL-001～003 与第 5 节约束；先记录 baseline 快照，再只修改 `codec.go` 解析相关部分并新增 `_test.go`。
- `ci_test`：读取 TODO-CI-001～006、第 6 节命令与 `delivery.ci`；按 rule_review → unit_test → compile → deploy → functional_test 执行并绑定同一候选工件。
- `ab_validate`：读取 REQ-009、TODO-AB-001～002 与 `delivery.ab`；仅在 CI 全部通过后，以未修改源码独立编译工件为基线、CI 工件为候选提交实验。
- `cd_release`：读取 REQ-010、TODO-CD-001 与 `delivery.cd`；仅在 CI 与 AB 都成功后，发布同一工件（canary），不重新编译。
- 本阶段不执行上述下游工作；后续节点不得降低本计划约束，如需调整需求应回到 requirement_plan 修改原计划。
