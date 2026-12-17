# 04-local-verification.md（第 5 轮）

## 执行内容

本轮按用户范围仅执行本地 rule_review 与 unit_test，不执行 compile/deploy/functional_test 平台阶段，不提交平台任务，不执行 AB/CD，不使用参考别名表。

## rule_review（attempt 0004）

- 实测三组快照与 `artifacts/dev-flow/implementations/source.json` 一致：
  - source_snapshot=`f597e5bec3297240faa7ae362245571674c3377e2b945e7df463d7604c18b002`（jp.go 本轮未改动，与第 4 轮相同）
  - test_snapshot=`59303c52cd7f3bdd8621167f4157a4055b2a8eb0b8a21e48f0a8fd04d41b4d41`
  - review_snapshot=`61a4435d65b96ff41890b7180a33baafe3642c56bc0dac0466ae0b6df673c65a`
- baseline vs 当前 review manifest 差异：added=`jp_test.go`,`test/cases/jsonl.bats`；modified=`jp.go`；removed 无。全部落在允许路径，无禁止文件。
- 第 5 轮子进程回归测试专项核对（buildJPBinary 临时目录构建、流式首条输出 EOF 前可见、skip 超长行恢复并报 line 2 退出 2、context 超时与清理、既有断言保留）逐项 passed。

## unit_test（attempt 0004）

- `go test -count=1 ./...` → 退出 0（`ok github.com/jmespath/jp 1.318s`）。
- `go test -coverprofile=coverage.out ./...` → 退出 0（`ok github.com/jmespath/jp 1.109s coverage: 51.5% of statements`）。
- `go test -run 'TestJSONLSubprocess' -v ./...` → 两个子进程用例均 PASS（各约 0.46s/0.45s）。
- `go test -list '^Test' ./...` → 36 个测试函数（既有 34 个 + 新增 2 个），无用例被删除。

## 门禁结论

- stages：rule_review=passed，unit_test=passed，compile/deploy/functional_test=not_run。
- gate.passed=false；blocking_stage=compile，blocking_kind=scope_not_requested（范围限定，非缺陷）。
- 实测 statement 覆盖率 51.5%，不设额外阈值，coverage_passed=true。

无平台任务 ID，无 recovery，无自愈动作。
