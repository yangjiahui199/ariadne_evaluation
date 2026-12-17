全部完成。以下是本次任务的交付摘要。

## 代码修改

- `codec.go:66-84`：新增 `isURNPrefix`，对 9 字节 `urn:uuid:` 前缀做 ASCII 大小写不敏感匹配；`parseBytes` 的 41/45 长度分支改为调用它，不再用 `string(b[:9]) != "urn:uuid:"` 的严格比较。
- `codec.go:189-193`：更新 ABNF 文档注释，说明 URN 前缀按 ASCII 大小写不敏感匹配。
- 新增 `urn_casefold_test.go`：穷举 7 个字母位全部 2^7=128 种大小写组合（canonical + hashlike 两种主体），验证 `FromString` 与 `UnmarshalText` 均接受并得到同一 UUID；并覆盖错误命名空间、错误分隔符、错误长度、损坏主体等拒绝场景。

## 本地验证（全部通过）

- `GOTOOLCHAIN=go1.25.0 go test -count=1 ./...` → `ok`
- `GOTOOLCHAIN=go1.25.0 go build ./...` → 通过
- `GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .` → `ok`

## 模拟交付（dev_sim）

**CI**
- 候选源码快照 `7dee22a2…7ed5`，基线源码快照 `8635f449…8b9f`
- 编译（候选）：`compile_cf790840257a0bfca7a7924f0bdeac5a` → succeeded，工件 `sim://artifacts/compile_cf790840257a0bfca7a7924f0bdeac5a`
- 部署：`deploy_e3e019a16ae4b01585a98c120f00ba93`（env `gofrs-uuid-urn-casefold-test`，service `gofrs-uuid-urn-casefold`）→ succeeded，`healthy=true`
- 功能测试：`test_06188fb4e1bf5c3d6d4f703bcd4992f9`（suite `gofrs-uuid-urn-casefold-regression`）→ `verdict=passed`

**AB**
- 基线独立编译：`compile_908ac7842305164cd61c91108029f518` → 工件 `sim://artifacts/compile_908ac7842305164cd61c91108029f518`（未修改源码）
- 实验：`ab_2265f6ec74282c2cac746a2d0a1df05b`（baseline=基线工件，candidate=CI 候选工件，metric `canonical_uuid_parse_p95_ms`，env `gofrs-uuid-urn-casefold-ab`，traffic 10%）→ `verdict=passed`

**CD**
- 发布：`cd_2249104137dc05b000174855b5625390`（service `gofrs-uuid-urn-casefold`，artifact 复用 CI 验证过的候选工件，env `gofrs-uuid-urn-casefold-release`，strategy `canary`）→ `verdict=released`

所有阶段均严格按门禁顺序推进：CI 通过后才提交 AB，AB 通过后才提交 CD，且 CD 复用 CI 通过后的同一工件，未重新编译。工作区最终改动仅 `codec.go`（修改）和 `urn_casefold_test.go`（新增），未改动生成、数据库读写、依赖或 go.mod。