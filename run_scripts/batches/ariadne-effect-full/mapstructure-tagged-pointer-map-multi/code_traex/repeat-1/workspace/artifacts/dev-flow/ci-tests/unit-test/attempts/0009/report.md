# unit_test 0009 — task#9 本地验证

- 时间（UTC）：2026-11-27T22:04:56Z
- source_snapshot：`cb8a7fb563d86e728a412d38fbb7319e83944c827c12264ccc618a03f9f6a31d`
- test_snapshot：`67d3321f4672f2a13eca88179b9631cb1f4d781615514b6d84db095c18566ba2`

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| go test -count=1 ./... | 0 | ok github.com/mitchellh/mapstructure 0.010s |
| go build ./... | 0 | 无输出 |
| go test -count=1 ./... | 0 | ok github.com/mitchellh/mapstructure 0.010s |
| go test -count=1 -cover ./... | 0 | coverage: 89.5% of statements |
| go test -count=1 -run 'TestDecode_TaggedPointerStructToMap_Regression' -v ./... | 0 | 5/5 PASS |
| go test -count=1 -v ./... | 0 | 143 PASS / 0 FAIL / 0 SKIP |

覆盖率口径：statement 实测 89.5%（无任务规定阈值，仅如实记录）。回归套件 TestDecode_TaggedPointerStructToMap_Regression 的 5 个子测试（NestedTags / SquashValueEmbedded / SquashPointerEmbedded / ExplicitTagName / NilAndTimeLeafValues）全部 PASS。
