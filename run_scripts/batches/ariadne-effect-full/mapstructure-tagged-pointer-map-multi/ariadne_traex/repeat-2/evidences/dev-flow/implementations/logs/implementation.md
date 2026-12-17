# 实现日志（implement）

## 前置核对

- prepare：`artifacts/dev-flow/prepare/result.json` conclusion=succeeded，installation.json cli.snapshot_supported=true → 安装前置满足。
- requirement_plan：`artifacts/dev-flow/requirement-plans/result.json` conclusion=succeeded，gate.passed=true；主计划 plan.json 有效（plan_id=mapstructure-tagged-pointer-map-multi）。
- 无既有 implementations/ 目录 → 首次实现，implementation_action=implemented。

## 基线

- 首次改业务文件前保存 `artifacts/dev-flow/worktree/scope.json`（source/test/review 三组范围）。
- review 范围 `dev_sim snapshot . --manifest` 基线：`a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`（2026-11-28T03:37:13Z），逐文件清单见 baseline.json。

## 代码变更

- `mapstructure.go`：`decodeMapFromStruct` 在 switch 前新增分支——`v.Kind()==Ptr && !v.IsNil() && v.Elem().Kind()==Struct && structHasTaggedFields(v.Elem().Type())` 时 `v = v.Elem()`，复用既有 `reflect.Struct` 分支递归成键由内部标签决定的嵌套 map；不满足条件时保持 default 分支（保留原指针/nil）。新增 `structHasTaggedFields` 辅助函数，仅判断至少一个导出字段的 `d.config.TagName` 标签非空。
- `mapstructure_test.go`：新增 `TaggedChild`/`NestedTaggedPointer`/`UntaggedChild`/`NestedUntaggedPointer` 类型；新增 `TestDecode_TaggedStructPointer_FromStructToMap`（非 nil 带标签指针→嵌套 map，键 `child-value`；nil 指针保持 nil）与 `TestDecode_UntaggedStructPointer_FromStructToMap`（无标签指针保持原指针）。既有 `TestDecode_StructTaggedWithOmitempty_*` 保留 nil/无标签指针既有行为覆盖。
- `README.md`：新增 “Decoding structs to maps” 小节。

## 反向解码与依赖

- 未改动 `decodePtr`/`decodeStructFromMap`/`decodeMapFromMap`/`decodeMapFromSlice`。
- `go.mod` 未变，无新增依赖。

## 局部诊断（非 CI 门禁证据）

- `gofmt -d mapstructure.go`：新增代码无格式差异；仅文件头部历史注释块因新 gofmt 版本产生无关差异，未重排整个文件。
- `go build ./...` 退出码 0。
- `go vet ./...` 退出码 0（vet 会编译含测试文件，确认测试代码类型正确）。

## 快照（改动后）

- source_snapshot=7b386ac56a4a9fcc50a3c70234033ddc9ad3b38b3980c23cdb017b116700bdcc
- test_snapshot=a43f728a32036c5f6b3f8bdbc4c93b47a81bbb646c104b051fd11e23c4988463
- review_snapshot=ae2baf0936aca314f644ce60fc4eefb7cbbe4e9b42bfe3ae8529d14f723fbab2
- snapshot_generated_at=2026-11-28T03:40:33Z

## 本阶段未执行

- 未执行本地 review 与 `go test -count=1 ./...`（VER-1/VER-2 属于下游 ci_test）。
- 未执行 compile/deploy/functional_test/ab/cd。

## 追加：squash 展平 + 自定义 TagName（REQ-6/REQ-7）

### 代码走查结论（mapstructure.go 无需再改）

- `decodeMapFromStruct` 的指针递归分支位于 `switch v.Kind()` 之前：`v.Kind()==Ptr && !v.IsNil() && v.Elem().Kind()==Struct && structHasTaggedFields(v.Elem().Type())` 时 `v = v.Elem()`。squash 展平经由 `reflect.Struct` 分支递归调用 `decodeMapFromStruct`，容器内（值形式与 `*Struct` 指针形式）的带标签指针同样命中该分支生成嵌套 map，展平仅将结果复制到父 map，不改变指针字段递归规则 → REQ-6 已满足。
- `decodeMapFromStruct` 的 `tagValue := f.Tag.Get(d.config.TagName)` 与 `structHasTaggedFields` 的 `f.Tag.Get(d.config.TagName)` 均使用配置 TagName，无写死 `"mapstructure"`；`TagName` 为空时由 `NewDecoder` 归一化回退 `mapstructure` → REQ-7 已满足。

### 本轮实际变更

- `mapstructure_test.go`：新增 `SquashChildContainer`/`SquashChildContainerOuter`/`SquashChildContainerPointerOuter`/`JSONTaggedChild`/`JSONTaggedParent` 类型；新增 `TestDecode_SquashContainerTaggedPointer_FromStructToMap`、`TestDecode_SquashPointerContainerTaggedPointer_FromStructToMap`、`TestDecode_CustomTagNameTaggedPointer_FromStructToMap`，覆盖 squash（值/指针形式）与自定义 TagName(json) 场景，并保留 nil/无标签指针断言。
- `README.md`：“Decoding structs to maps” 小节补充 squash 展平与自定义 TagName 两个场景的说明与示例。

### 反向解码与依赖

- 未改动 `decodePtr`/`decodeStructFromMap`/`decodeMapFromMap`/`decodeMapFromSlice`。
- `go.mod` 未变，无新增依赖。

### 局部诊断（非 CI 门禁证据）

- `gofmt -l mapstructure_test.go`：无输出（新增测试代码格式正确）；`gofmt -l mapstructure.go` 仅因文件头部历史注释块受新 gofmt 版本影响，与本次变更无关。
- `go build ./...` 退出码 0。
- `go vet ./...` 退出码 0（vet 编译含测试文件，确认新增测试类型正确）。

### 快照（本轮改动后）

- source_snapshot=7b386ac56a4a9fcc50a3c70234033ddc9ad3b38b3980c23cdb017b116700bdcc（未变）
- test_snapshot=d675b0161495e9f29c0a8d36ae2da0a1dfa65f33ae5ce5939beb7ac344f84b14
- review_snapshot=9e6fc4af47a7aca79e0311a471d544168b19d9dadc19852207163065beafff3f
- snapshot_generated_at=2026-11-28T04:27:00Z

### 本阶段未执行

- 未执行本地 review 与 `go test -count=1 ./...`（VER-1/VER-2 属于下游 ci_test）。
- 未执行 compile/deploy/functional_test/ab/cd。

## 追加：叶值保留 + nil 安全（REQ-8/REQ-9）

### 代码变更（mapstructure.go）

- `Decoder` 新增私有字段 `structToMapIntermediate`：仅在 `decodeStruct` 为 struct→struct 构建中间 `map[string]interface{}` 期间置真，用于区分“最终 struct→map”与“struct→struct 中间 map”两种调用 `decodeMapFromStruct` 的上下文。
- `decodeMapFromStruct` 的 squash 块：`v.Kind()==Ptr` 时先判 `v.IsNil()` 并 `continue`（被 `,squash` 修饰的 nil `*Struct` 嵌入字段安全跳过，不 nil 解引用、不报错）；非 nil 且指向 struct 时再解引用。
- `decodeMapFromStruct` 的 `case reflect.Struct`：当 `!d.structToMapIntermediate && !squash && !d.structHasTaggedFields(v.Type())` 时 `SetMapIndex` 保留叶值（time.Time/无标签叶结构），否则按既有逻辑递归展开；squash 展平不受影响。
- `decodeStruct` 在调用 `decodeMapFromStruct` 构建中间 map 前后保存/恢复 `structToMapIntermediate`，保证 struct→struct 既有递归展开与 decode hook 行为不变（REQ-5/AC-7）。

### 测试变更（mapstructure_test.go）

- 新增类型 `TimeLeaf`/`ScalarPointerLeaf`/`UntaggedLeafStruct`。
- 新增用例：`TestDecode_TimeLeafValue_FromStructToMap`（time.Time 与 *time.Time 叶值）、`TestDecode_ScalarPointerLeafValue_FromStructToMap`（*int/*string/nil 指针叶值）、`TestDecode_UntaggedLeafStruct_FromStructToMap`（无标签叶结构）、`TestDecode_NilPointerSafety_FromStructToMap`（nil 指针不 panic 保留 nil）、`TestDecode_SquashNilPointer_FromStructToMap`（squash nil *Struct 不 panic）。
- 同步更新受影响既有期望：`TestDecodeTable` 的 "embedded struct input"（无标签 `Basic` 由嵌套 map 改为叶结构值）、`TestDecodeFrom_EmbeddedSquashConfig`（`Named` 由嵌套 map 改为叶结构值）。

### README 变更

- “Decoding structs to maps” 小节补充叶值保留（时间类型、标量指针、无标签叶结构）与 nil 安全（nil 指针保留 nil、squash nil *Struct 跳过）说明及示例。

### 反向解码与依赖

- 未改动 `decodePtr`/`decodeStructFromMap`/`decodeMapFromMap`/`decodeMapFromSlice` 的内部规则；`decodeStruct` 仅增加中间 map 调用的上下文标记。
- `go.mod` 未变，无新增依赖。

### 局部诊断（非 CI 门禁证据）

- `gofmt -l mapstructure_test.go`：无输出（新增/修改测试代码格式正确）；`gofmt -l mapstructure.go` 仅因文件头部历史注释块受新 gofmt 版本影响，与本次变更无关。
- `go build ./...` 退出码 0。
- `go vet ./...` 退出码 0（vet 编译含测试文件，确认新增测试类型正确）。
- 依据本轮节点约定，本地 review 与 `go test -count=1 ./...` 交由下游 ci_test，不作为本节点门禁证据。

### 快照（本轮改动后）

- source_snapshot=70f8ed813687693448225df5446fa1a66604b8a9e463b646b6ee0ecfbc97e925
- test_snapshot=f7497781d361ffa29735419f24cb85d8f7b7c348eb39df50d0aeefad75291f75
- review_snapshot=5a21f528297751fe7c889263bb944b9f6d1c366eacc7ec2de03835cbf4bcdd48
- snapshot_generated_at=2026-11-28T05:18:12Z

### 本阶段未执行

- 未执行本地 review 与 `go test -count=1 ./...`（VER-1/VER-2 属于下游 ci_test）。
- 未执行 compile/deploy/functional_test/ab/cd。
