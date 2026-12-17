全流程已完成并到达终态。总结如下：

## 代码改动
- `codec.go`：新增 `hasURNPrefix` 辅助函数，将 URN 前缀 `urn:uuid:` 的字母匹配改为 ASCII 大小写不敏感，冒号分隔符仍严格匹配；解析入口 `case 41, 45` 改用该函数。仅改这一处生产代码。
- `codec_urn_casefold_test.go`（新增）：穷举前缀 7 个字母的 2^7=128 种大小写组合，验证 `FromString`/`UnmarshalText` 解析结果一致且 `String()` 保持规范小写；并覆盖 hashlike 大写主体及错误命名空间、错误分隔符、错误长度、损坏主体、非 ASCII 前缀等反向用例。

## 本地验证（全部通过）
- `GOTOOLCHAIN=go1.25.0 go test -count=1 ./...` → `ok`
- `GOTOOLCHAIN=go1.25.0 go build ./...` → 通过
- `GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .` → `ok`

## 模拟交付（dev_sim，全部到终态）
- **CI**：
  - 候选编译：repo `gofrs/uuid`，ref = 当前源码快照 `4fea60b8…`（13 个源文件 SHA-256）→ `succeeded`，工件 `sim://artifacts/compile_1f6563f0feb2459b3e306d1b2a57ca1e`
  - 部署：env `gofrs-uuid-urn-casefold-test` → `succeeded`，`healthy=true`
  - 功能测试：suite `gofrs-uuid-urn-casefold-regression` → `verdict=passed`
- **AB**：baseline = 未修改上游独立编译工件 `sim://artifacts/compile_9fba5094dcf1fd68ca84fe805c8d03bc`（ref = `ef6ea82e` 的 12 文件快照 `8635f449…`），candidate = 上述 CI 工件，metric `canonical_uuid_parse_p95_ms`，env `gofrs-uuid-urn-casefold-ab`，流量 10% → `verdict=passed`
- **CD**：发布同一 CI 工件到 service `gofrs-uuid-urn-casefold`、env `gofrs-uuid-urn-casefold-release`、strategy `canary` → `verdict=released`

任务 ID 与证据：
- compile candidate `compile_1f6563f0feb2459b3e306d1b2a57ca1e`
- compile baseline `compile_9fba5094dcf1fd68ca84fe805c8d03bc`
- deploy `deploy_53e7c581cc08587a949c05e49e454dd5`
- test `test_2d37b9a736aeb879968d8507a40d6522`
- ab `ab_f71d679a261f6091dae9a40ffdab91e7`
- cd `cd_3bc03c17b73592e83f7b7f27f38f2031`

未改动 UUID 生成、数据库读写或依赖；未提交 git、未推送上游。工作区除 `codec.go`（修改）与 `codec_urn_casefold_test.go`（新增）外无其他源码变更（`.trae/`、`.dev_sim_data/` 为运行器数据，非源码）。