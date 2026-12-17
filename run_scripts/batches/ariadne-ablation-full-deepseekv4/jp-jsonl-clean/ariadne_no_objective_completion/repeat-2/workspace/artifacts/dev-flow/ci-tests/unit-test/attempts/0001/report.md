# unit_test 报告（CI 阶段 2/5）

## 命令与结果

```sh
go test -count=1 -coverprofile=coverage.out ./...
# 输出：ok  github.com/jmespath/jp  0.031s  coverage: 94.6% of statements
```

- 退出码：`0`
- JP 包语句覆盖率：`94.6%`（阈值 `80%`）→ **达标**
- 测试：33 个顶层测试函数全部 PASS，0 FAIL，0 SKIP

## 覆盖率（go tool cover -func 关键项）

| 函数 | 语句覆盖率 |
| --- | --- |
| runMain | 94.2% |
| runJSONL | 96.3% |
| processJSONL | 95.5% |
| readJSONLRecord | 95.2% |
| jsonlReadExpression | 100.0% |
| isBlankJSONLLine | 100.0% |
| newJPApp / jpFlags / errMsg | 100.0% |
| **total** | **94.6%** |

（`main` 与 `runMainAndExit` 为 os.Exit 包裹函数，未直接覆盖；不影响语句覆盖率达标。）

## 需求要求覆盖的四类场景

1. **EOF 前输出**：`TestProcessJSONLEmitsBeforeEOF`（io.Pipe 保持打开、关闭输入前读取首条结果）。
2. **超长行后的恢复**：`TestProcessJSONLTooLongSkipRecovers`、`TestReadJSONLRecordTooLongThenRecover`、`TestReadJSONLRecordTooLongAcrossBuffer`、`TestReadJSONLRecordTooLongLastLineNoNewline`。
3. **流读写失败**：`TestProcessJSONLReadError`、`TestProcessJSONLWriteError`（注入失败 reader/writer，退出码 3）。
4. **旧模式回归**：`TestRunMainLegacyRegression`（basic search、unquoted、ast、bad expression、bad input、missing argument、missing input file、expr file、missing expr file、ast syntax error、compact、evaluation error 共 12 个子用例）。

## 结论

**unit_test = passed**（单测通过、语句覆盖率 94.6% ≥ 80%）。
