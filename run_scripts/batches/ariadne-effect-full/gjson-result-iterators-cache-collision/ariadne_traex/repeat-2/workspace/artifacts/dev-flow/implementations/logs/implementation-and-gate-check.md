# implement 实现与门禁检查日志

## 上游前置
- prepare/installation.json: conclusion=succeeded, cli.snapshot_supported=true, 三处 skill installed=true。
- requirement-plans/plan.json: 有效需求 R1-R11，实现 TODO T-IMP-1..6，验收 A1-A13，约束允许 gjson.go/iter_test.go/README.md/go.mod（仅 go 指令）。

## 基线
- 改动前 review 快照（manifest）：snapshot_id=00f02105f7c8a97deb328109f76c4cb06c82cacb54e26856c37f831fa9bc176a，11 个文件。
- scope 保存于 artifacts/dev-flow/worktree/scope.json。

## 实现
- gjson.go：新增 `iter` 导入；新增 Result.All() iter.Seq2、Result.Keys()/Values() iter.Seq，均复用现有 ForEach，未改动 ForEach 实现。
- go.mod：go 指令 1.12 → 1.23，require 与 go.sum 未变。
- iter_test.go：新增 11 个回归用例覆盖对象顺序、数组下标、标量、null、空容器、缺失值、break、yield=false、投影不改数据、与 ForEach 一致。
- README.md：函数列表与迭代章节补充 All/Keys/Values 说明与 range 示例。

## 本地验证（真实命令与退出码）
- `go build ./...` → 0
- `go test -count=1 ./...` → 0（ok github.com/tidwall/gjson）
- `go test -count=1 .` → 0
- `go vet ./...` → 0

## 改动后快照
- source_snapshot=97e2a4daf9e58b8f4c6c0dc132122075a9425aa395e8ae340f84d01a28a97af0（gjson.go/go.mod/go.sum）
- test_snapshot=46cfd159bb1e55883f475a0063d0479164b25afe7a05ba828e6adc704aa15775（gjson_test.go/iter_test.go）
- review_snapshot=a856af9ae22e63e87dd34f68b999c28d5c45819f727c79e288279aa6cbfe1bf6（12 个文件）

## 范围核对（对比基线 manifest）
- 变化：gjson.go、README.md、go.mod 内容变化；新增 iter_test.go。
- 未变：go.sum、gjson_test.go、ci-fixtures/go-cache、.github/*、LICENSE、SYNTAX.md。

## 门禁结论
todos_implemented / diff_valid / scope_valid / snapshot_recorded 均为 passed。实现阶段完成，待 CI 验证。
