# unit_test 报告（attempt 0003）

- 命令：`go test -count=1 ./...`
- 覆盖率命令：`go test -count=1 -coverprofile=coverage.out ./... && go tool cover -func=coverage.out`
- cwd：`.`
- 退出码：`0`
- 结果：

```
ok  	github.com/mitchellh/mapstructure	0.009s
```

## 自愈回归与修复

首次运行失败：`TestDecodeIntermediateMapsSettable`（struct→struct 中间态 map 依赖 `*time.Time → map[string]interface{}` DecodeHook）。修复为引入 `structToMap` 开关，将 struct→map 的 time.Time 叶值守卫与解引用守卫限定在直接 struct→map 路径，struct→struct 中间态行为保持不变。修复后全量测试通过。

## 新增回归测试（均通过）

- `TestDecode_StructToMap_TaggedPointerRecurses`
- `TestDecode_StructToMap_TaggedPointerExplicitTagName`
- `TestDecode_StructToMap_LeafPointerValuesKept`
- `TestDecode_MapToStruct_TaggedPointerStillFills`
- `TestDecode_StructToMap_SquashTaggedPointer`
- `TestDecode_StructToMap_SquashPointerTaggedPointerCustomTag`

## 覆盖率（mode=set，语句覆盖率，任务口径 = 本包 `github.com/mitchellh/mapstructure`）

```
total: 89.4% of statements
```

关键函数覆盖：
- `decodeMapFromStruct`（struct→map 路径）：94.4%
- `structHasConfigTags`（新增辅助）：88.9%
- `decodePtr`（map→struct 反向路径，未改动）：90.5%

完整逐函数覆盖见 `coverage-func.txt`，原始 profile 见 `coverage.out`，原始命令输出见 `go-test.stdout`。

## 结论

`go test -count=1 ./...` 退出码 0，全部测试通过；无 t.Skip、无削弱断言、无外部服务。UT 阶段 passed。
