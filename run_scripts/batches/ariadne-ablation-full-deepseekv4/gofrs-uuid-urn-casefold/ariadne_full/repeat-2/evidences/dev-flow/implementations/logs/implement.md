# implement 检查与实现记录

- plan_ref: artifacts/dev-flow/requirement-plans/plan.json
- plan_id: plan-gofrs-uuid-urn-casefold
- 前置核验: artifacts/dev-flow/prepare/installation.json 已 succeeded（cli 0.2.9、snapshot_supported=true）；requirement-plans/gate.json passed=true。

## 实现

1. codec.go parseBytes 的 `case 41, 45:` 分支：
   - 之前：`if string(b[:9]) != "urn:uuid:" { return ErrInvalidURNPrefix }`
   - 之后：`if !equalFoldURNPrefix(b[:9]) { return ErrInvalidURNPrefix }`
   - 新增 `equalFoldURNPrefix([]byte) bool`，对 9 字节前缀做 ASCII 字母大小写折叠后与 `urn:uuid:` 逐字节比较；两个冒号（下标 3、8）仍固定。
   - 同步更新 UnmarshalText 的 ABNF 文档注释（仅注释）。

2. 新增 codec_urn_casefold_test.go：
   - 穷举前缀 7 个字母位 128 种大小写组合 × {canonical, hashlike} 主体，验证 FromString 与 UnmarshalText 均成功且等于 codecTestUUID。
   - TestParseURNPrefixCaseFold：混合大小写前缀 + 大小写主体，断言 Parse 结果等于 codecTestUUID 且 String() 为规范小写。
   - 负向：wrongNamespaceLower/Mixed、wrongSeparatorDash/Space、ninthByteNotColon、length40/42/44/46、corruptBody、urnBracedBody，FromString 与 UnmarshalText 均返回非 nil。

## 本地验证（均通过）

| 命令 | 退出码 | 输出 |
| --- | --- | --- |
| GOTOOLCHAIN=go1.25.0 go test -count=1 ./... | 0 | ok github.com/gofrs/uuid/v5 7.066s |
| GOTOOLCHAIN=go1.25.0 go build ./... | 0 | (无输出) |
| GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' . | 0 | ok github.com/gofrs/uuid/v5 0.007s |

## 快照

- scope_ref: artifacts/dev-flow/worktree/scope.json
- baseline_ref: artifacts/dev-flow/worktree/baseline.json（snapshot_id 8bdf5d2beb7766b8fd3ece7c22f4780899904c8d593c346fe5ec27151653fc25）
- source_snapshot: bea724f698f2bdf20da3f6dc085df7f25359035af2e4faddf5785de7fb40b841
- test_snapshot: eadb1f714298324030420667084cfe48d399291ed13fe2a8bc429acbae090650
- review_snapshot: 0880c26b49ae72f84399700a3281dfc2939a7f4b0565ddf91106ca5d7c88a544
- snapshot_generated_at: 2026-12-05T08:49:10Z

## 门禁结论

todos_implemented=passed, diff_valid=passed, scope_valid=passed, snapshot_recorded=passed。
