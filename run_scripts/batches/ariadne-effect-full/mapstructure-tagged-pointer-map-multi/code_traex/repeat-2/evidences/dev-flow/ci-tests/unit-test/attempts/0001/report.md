# ci_test unit_test 报告

- 阶段：unit_test（本地真实单元测试）
- 时间：2026-11-27T20:15:04Z
- 执行命令：`go test -count=1 ./...`
- 退出码：0

## 结果

```
ok  	github.com/mitchellh/mapstructure	0.010s
```

## 覆盖率

- 命令：`go test -count=1 -cover ./...`
- 结果：`ok github.com/mitchellh/mapstructure 0.010s coverage: 89.4% of statements`
- 口径：statements（任务/计划未给定覆盖率阈值，如实记录实测值）。

## 新增用例（本轮目标场景）

`go test -count=1 -run 'TestDecode_TaggedPointer|TestDecode_TaggedPointerDeep|TestDecode_TaggedPointerNil' -v ./...` 结果：

```
=== RUN   TestDecode_TaggedPointer_FromStructToMap
--- PASS: TestDecode_TaggedPointer_FromStructToMap (0.00s)
=== RUN   TestDecode_TaggedPointerNil_FromStructToMap
--- PASS: TestDecode_TaggedPointerNil_FromStructToMap (0.00s)
=== RUN   TestDecode_TaggedPointerDeep_FromStructToMap
--- PASS: TestDecode_TaggedPointerDeep_FromStructToMap (0.00s)
PASS
ok  	github.com/mitchellh/mapstructure	0.007s
```

覆盖：
- 单层带标签指针字段展开为嵌套 map，键为内部标签名（`vstring`/`vint`）；
- 多层嵌套指针逐层展开，内层键由内部标签决定；
- nil 指针字段不展开为 map。

## 既有用例回归

`go test -count=1 ./...` 全绿（退出码 0），既有 map→struct、squash、nil 指针、标量指针、slice/map/array 等用例均通过，无回归。

## 结论

- 命令真实执行，退出码 0；
- 覆盖率 89.4% statements（无阈值要求，如实记录）；
- unit_test 通过（passed）。
