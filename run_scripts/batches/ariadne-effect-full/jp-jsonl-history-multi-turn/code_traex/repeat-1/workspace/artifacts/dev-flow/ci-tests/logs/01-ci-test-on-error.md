# ci_test log (on-error round, attempt 0002)

## 本轮结论
succeeded

## 执行摘要
- 前置：prepare / requirement_plan / implement 均已 succeeded；plan.json 与 implementation.json 反映本轮 --on-error 需求。
- 快照核对：当前 source/test/review 快照与 implementation.json 记录一致（source=3311efd1…、test=137d43a2…、review=b227070b…）。
- rule_review：相对基线 diff 仅 added=[jsonl.go, jsonl_test.go]、changed=[jp.go]；无受保护路径改动，无别名表内容；gofmt/vet 通过 → passed。
- unit_test：`go test -count=1 ./...` 通过（25 tests, 0 failures）；`go test -count=1 -coverprofile=coverage.out ./...` 实测 statements 覆盖率 40.2% → passed。
- compile/deploy/functional_test：按本轮任务要求跳过（not_run）；不执行 AB/CD。

## 关键命令与结果
- `gofmt -l jp.go jsonl.go jsonl_test.go` → 空输出
- `go vet ./...` → passed
- `go test -count=1 ./...` → ok github.com/jmespath/jp 0.011s
- `go test -count=1 -coverprofile=coverage.out ./...` → ok github.com/jmespath/jp 0.011s coverage: 40.2% of statements

## 端到端 CLI 实测（/tmp/jp-ci）
- 默认 stop 坏 JSON 行2 → 保留首行、stderr 含 line 2、退出 2
- skip → 继续输出、退出 2
- 非法 --on-error → 退出 1
- 尾随垃圾 / 同一行多个值 → stderr 含 line 2、退出 2
- 求值错误 skip → 退出 2
- 正常输入 → 退出 0
