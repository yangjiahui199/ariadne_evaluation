# 本地验证日志（第 4 轮：--max-record-bytes）

## 执行顺序

1. rule_review：重算 source/test/review 三组快照并与 baseline manifest 差异比对。
   - source_snapshot=`f597e5bec3297240faa7ae362245571674c3377e2b945e7df463d7604c18b002`（jp.go/go.mod/go.sum/Makefile，4 entries）
   - test_snapshot=`767a121789e4190019a320e6756261d0c266aeda67ba4e6d6b78aba9d3be0d34`（jp_test.go/test/cases，3 entries）
   - review_snapshot=`9f4ad8e21c709d5cb50a0b62b1fe38351c5f29d4ac9689a662020f797a9e17e7`（.，112 entries）
   - 差异：added=`jp_test.go`,`test/cases/jsonl.bats`；modified=`jp.go`；removed=无。全部落在允许路径，无违规。passed。
2. unit_test：`go test ./...` 退出 0（0.005s）；`go test -coverprofile=coverage.out ./...` 退出 0（0.012s，51.5% of statements）。passed。
3. CLI 回归：`go build -o jp .` 退出 0；`test/vendor/bats/libexec/bats test/cases` 1..42 全绿，退出 0。
4. 边界抽查：默认 1048576 下，1048576 字节记录退出 0，1048577 字节记录退出 2（`record on line 1 exceeds --max-record-bytes=1048576`）。

## 结论

本地 rule_review 与 unit_test 均通过；compile/deploy/functional_test 按本轮范围不执行（not_run），未提交任何平台任务，故完整 CI 门禁未达成，conclusion=failed（blocking_stage=compile，blocking_kind=scope_not_requested）。非代码/测试缺陷。
