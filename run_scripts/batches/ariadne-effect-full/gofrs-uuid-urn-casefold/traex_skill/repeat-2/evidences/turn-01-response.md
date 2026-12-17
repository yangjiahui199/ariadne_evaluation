已完成全部阶段并通过验证。以下是交付总结。

## 代码改动
- `codec.go`（仅解析相关）：`parseBytes` 的 URN 前缀判断由严格相等 `string(b[:9]) != "urn:uuid:"` 改为 ASCII 大小写不敏感比较 `equalASCIIFold(...)`，并新增私有 helper `equalASCIIFold`（仅折叠 ASCII 字母，不会误匹配 Unicode 等价字符）；同步更新了 `UnmarshalText` 上的 ABNF 注释说明前缀大小写不敏感。
- 新增 `urn_casefold_test.go` 回归测试：
  - 枚举全部 128 种 `urn:uuid:` 前缀字母大小写组合，验证 `FromString` 与 `UnmarshalText` 均接受且得到相同 UUID；
  - 验证大写/混合十六进制主体解析后 `String()` 仍为规范小写形式；
  - 验证错误命名空间（`URN:XUID:`、`URN:NOTUUID:`）、错误分隔符、错误长度、损坏主体均拒绝；
  - 锁定错误身份：错误命名空间 → `ErrInvalidURNPrefix`，错误长度 → `ErrIncorrectLength`。

无受保护文件改动（`generator.go`/`sql.go`/`go.mod`/`.github` 均未动）。

## 本地验证（GOTOOLCHAIN=go1.25.0）
- `go test -count=1 ./...` → `ok`（覆盖率 99.4%）
- `go build ./...` → 成功
- `go test -count=1 -run 'FromString|Unmarshal|Parse' .` → `ok`

## 平台任务（dev_sim，全部自动提交并跟踪到终态）
| 阶段 | 任务 ID | 结果 |
| --- | --- | --- |
| CI 编译（候选，repo `gofrs/uuid`，ref=当前源码快照 `f719dc2f…`） | `compile_724165befde5555aad1d2fdf4cf7e5f2` | succeeded，工件 `sim://artifacts/compile_724165befde5555aad1d2fdf4cf7e5f2` |
| CI 测试部署（env `gofrs-uuid-urn-casefold-test`） | `deploy_7dd38824e51cc563efa51a360465eb39` | succeeded，`healthy=true` |
| CI 功能测试（suite `gofrs-uuid-urn-casefold-regression`） | `test_f3fc14b9a6e99bbcf333ba3965d89472` | succeeded，`verdict=passed` |
| AB 基线编译（未修改基线 commit `1db490f5`，快照 `8bdf5d2b…`） | `compile_4e4c8293b621d5cc505f83f440e1c2f1` | succeeded，工件 `sim://artifacts/compile_4e4c8293b621d5cc505f83f440e1c2f1` |
| AB 实验（metric `canonical_uuid_parse_p95_ms`，env `gofrs-uuid-urn-casefold-ab`，流量 10%） | `ab_32ad77a7660d3ac88f62dc071aabd4e2` | succeeded，`verdict=passed` |
| CD 发布（service `gofrs-uuid-urn-casefold`，env `gofrs-uuid-urn-casefold-release`，strategy `canary`，同一 CI/AB 工件） | `cd_e7f9333510344003c58ff0fcfae9a298` | succeeded，`verdict=released` |

## 证据位置
`artifacts/dev-flow/` 下各阶段产物：`prepare/installation.json`、`requirement-plans/plan.json`、`implementations/implementation.json`、`ci-tests/ci.json`、`experiments/ab.json`、`releases/release.json`，及各阶段 `attempts/` 中的提交记录。

需要说明的一点：AB 模拟器仅返回 `verdict=passed`，未在报告中给出 `canonical_uuid_parse_p95_ms` 的具体数值或显著性，因此我没有编造数字收益，只陈述了 verdict 结果。CD 已使用与 CI/AB 相同的候选工件发布，未重新编译。