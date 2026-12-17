# Unit Test — attempt 0003

- 时间：2026-11-27T21:02:55Z
- 计划：rp-mapstructure-tagged-pointer-map
- 结论：passed

## 命令与退出码

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go test -count=1 -v ./...` | 0 |
| `go test -count=1 -cover ./...` | 0 |

- Go 版本：`go1.24.4 linux/amd64`
- module：`github.com/mitchellh/mapstructure`（go.mod `go 1.14`，无变更）

## 结果

`go test -count=1 ./...` 输出：`ok github.com/mitchellh/mapstructure 0.009s`，退出码 0，全量测试通过。

覆盖率（无阈值要求，按实测口径记录）：`coverage: 89.5% of statements`。

## 本轮新增用例（全部 PASS）

- `TestDecode_TaggedPointer_FromStructToMap`
- `TestDecode_TaggedPointerDeep_FromStructToMap`
- `TestDecode_TaggedPointerNil_FromStructToMap`
- `TestDecode_TaggedPointerSquash_FromStructToMap`（squash 展平嵌入容器内带标签指针）
- `TestDecode_TaggedPointerCustomTagName_FromStructToMap`（自定义 `DecoderConfig.TagName="other"`）
- `TestDecode_LeafValues_FromStructToMap`（时间值/`*time.Time`/标量指针/无标签叶结构指针保持原样）
- `TestDecode_NilEmbeddedPointerSquash_FromStructToMap`（被 `,squash` 展平的 nil 嵌入指针不 panic）

verbose 运行确认上述 7 个用例均 `--- PASS`，且既有用例全部通过，无回归（含 map→struct 反向解码、squash、nil 指针、标量指针、slice/map/array 等场景）。

## 证据

- `go-test.log`：`go test -count=1 ./...` 原始输出
- `go-test-verbose.log`：`go test -count=1 -v ./...` 原始输出
- `go-test-cover.log`：`go test -count=1 -cover ./...` 原始输出
