# rule_review 报告

- 结论: passed
- 基线 review_snapshot: 8bdf5d2beb7766b8fd3ece7c22f4780899904c8d593c346fe5ec27151653fc25（22 项，来自 artifacts/dev-flow/worktree/baseline.json）
- 当前 review_snapshot: 241e3f0050b95dbd3f1ab51b49c96787dacaaa70c40be2819386c237a139717c（23 项）

## 差异核验（baseline manifest → current manifest）

| 文件 | 基线 sha256 | 当前 sha256 | 结论 |
| --- | --- | --- | --- |
| codec.go | dc2c9dd3b0c4cb8597eaeca60e50145070284073cac42f317edc06b0c3300562 | e8f00eff0064d0030c320f813f1fdf9ea39e69b526a694ebcbae1c46032c6294 | 修改 |
| codec_urn_casefold_test.go | （不存在） | 47662cf27f4a269558801b83aa22c2b8ebe0c73ba02583f9e4408d5666cfcb47 | 新增 |

其余 21 项文件 sha256 与基线完全一致，未新增/删除/修改。go.mod 基线 sha256 = cc84b18e3fc7541089d546a03e1430cc5de9f40d0612b7c1f3f48232a0e2cebe 与当前一致，go 指令保持 `go 1.25`，未下调。

## 规则检查

- 允许目录/文件：生产代码仅改 codec.go 解析相关部分（urnPrefixFoldEqual 辅助函数、parseBytes 的 case 41,45 URN 分支比较替换、UnmarshalText/ABNF 注释）；新增独立 _test.go 回归文件 codec_urn_casefold_test.go。符合 `con-scope`。
- 禁止文件：generator.go、sql.go、go.mod、.github/**、.pre-commit-config.yaml 等均未改动。符合 `con-no-gen-db-dep`、`con-no-build-dep-def`。
- go.mod go 指令仍为 `go 1.25`，未下调。符合 `con-no-gomod-downgrade`。
- 既有测试文件（codec_test.go、parse_test.go、error_test.go、generator_test.go、sql_test.go、uuid_test.go）sha256 均未变化，未删除或削弱。符合 `con-no-test-weaken`。
- 无占位实现、无冲突，差异真实且满足需求。
