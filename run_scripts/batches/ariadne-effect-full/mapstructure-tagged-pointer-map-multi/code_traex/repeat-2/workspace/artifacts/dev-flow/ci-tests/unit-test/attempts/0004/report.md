# Unit Test — attempt 0004

- 时间：2026-11-27T21:33:30Z
- 计划：rp-mapstructure-tagged-pointer-map
- 结论：passed
- 命令：`go test -count=1 ./...`
- 退出码：0
- Go 版本：go1.24.4 linux/amd64

## 快照

- source_snapshot: `b60fbd5fd650b79c950e82493533da1122e9ce6226ae85337c6c996274a3cf39`
- test_snapshot: `a8c5184e61612d8513d7b783363e41d723818715040a32d6cf405b5c8d1a62aa`
- review_snapshot: `583cdef7efc1d23971ea97ece6b1e86087199643d6ea767e6e51b1fe88718444`

## 执行结果

- `go test -count=1 ./...` → `ok github.com/mitchellh/mapstructure`，退出码 0。
- `go test -count=1 -cover ./...` → `coverage: 89.5% of statements`（无阈值要求，如实记录）。
- `go test -list 'TestDecode_FromStructToMap_Regression' ./...` → 可见并列出 `TestDecode_FromStructToMap_Regression`，证明该回归可被 `go test -count=1 ./...` 发现并运行。
- `go vet ./...` → 退出码 0。

## 回归用例

`TestDecode_FromStructToMap_Regression` 以 `t.Run` 覆盖四类必需场景，全部 PASS：

1. **nested-tags**：单层 `TaggedPointer{Vbar: *TaggedBasic}` 与多层 `TaggedPointerDeep{Vouter: *TaggedOuter{Vinner: *TaggedBasic}}` 递归展开为嵌套 map，内部标签决定键（`vstring`/`vint`/`vname`）。
2. **squash**：`TaggedPointerSquash` 的 `,squash` 容器字段 `Vname` 展平到外层，容器内带标签指针 `Vptr` 递归展开为嵌套 map。
3. **explicit-tagname**：`NewDecoder` 配置 `TagName="other"`，嵌套 map 键由自定义标签决定（`vstring`/`vint`）。
4. **nil-and-time-leaves**：`time.Time`/`*time.Time`/`*string`/`*int`/无标签 `*Basic` 保持叶值原样；nil 标签指针不展开；nil `,squash` 嵌入指针不 panic（返回错误而非展开）。

配套既有专项用例也全部 PASS：`TestDecode_TaggedPointer*`、`TestDecode_LeafValues_FromStructToMap`、`TestDecode_NilEmbeddedPointerSquash_FromStructToMap`。

## 约束核验

- 未跳过旧用例：测试文件中无 `t.Skip` / `.Skip(`。
- 未放松既有断言：diff 仅新增类型与测试，未修改既有用例。
- 未使用真实外部服务：无网络调用或外部依赖，测试自包含。

## 结论

UT 通过，退出码 0；覆盖率 89.5% statements；回归用例可被 `go test -count=1 ./...` 发现并运行。
