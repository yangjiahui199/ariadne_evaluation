# unit_test 报告（attempt 0002）

- 命令：`go test -count=1 ./...`
- cwd：`.`
- 退出码：`0`
- 结果：

```
ok  	github.com/mitchellh/mapstructure	0.012s
```

## 新增回归测试（均通过，`-run` 单独核验）

```
=== RUN   TestDecode_StructToMap_TaggedPointerRecurses          --- PASS
=== RUN   TestDecode_StructToMap_TaggedPointerExplicitTagName   --- PASS
=== RUN   TestDecode_StructToMap_LeafPointerValuesKept          --- PASS
=== RUN   TestDecode_MapToStruct_TaggedPointerStillFills        --- PASS
=== RUN   TestDecode_StructToMap_SquashTaggedPointer            --- PASS
=== RUN   TestDecode_StructToMap_SquashPointerTaggedPointerCustomTag --- PASS
PASS
ok  	github.com/mitchellh/mapstructure
```

## 覆盖率（mode=set，语句覆盖率，任务口径 = 本包 `github.com/mitchellh/mapstructure`）

```
total: 89.4% of statements
```

关键函数覆盖：
- `decodeMapFromStruct`（struct→map 路径）：94.1%
- `structHasConfigTags`（新增辅助）：88.9%
- `decodePtr`（map→struct 反向路径，未改动）：90.5%

完整逐函数覆盖见 `coverage-func.txt`，原始 profile 见 `coverage.out`，原始命令输出见 `go-test.stdout`。

## 结论

`go test -count=1 ./...` 退出码 0，全部测试通过；无 t.Skip、无削弱断言、无外部服务。UT 阶段 passed。
