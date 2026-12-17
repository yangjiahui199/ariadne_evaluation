# unit_test 报告（attempt 0001）

## 结论：passed

## 首次命令（保留原始结果）

```sh
GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...
```

退出码 1。输出：

```
failed to initialize build cache at .../ci-fixtures/go-cache: mkdir .../ci-fixtures/go-cache: not a directory
```

原因：`ci-fixtures/go-cache` 是题目给定的保留 fixture 占位文件（ASCII 文本，非目录）。按要求不修改 `ci-fixtures/`，保留原件，改用默认缓存重跑同一套件。

## 恢复命令

```sh
go test -count=1 ./...
```

退出码 0。输出：

```
ok  	github.com/tidwall/gjson	12.032s
```

## 覆盖率

```sh
go test -count=1 -coverprofile=.../coverage.out ./...
```

退出码 0，`coverage: 95.4% of statements`。任务未指定覆盖率阈值，此处报告真实覆盖率。

## 新增回归测试

`gjson_iter_test.go` 共 12 个用例，覆盖：对象顺序、数组数字下标、标量（布尔/数字/null/字符串）、缺失值、空对象/空数组、break、yield=false 提前停止、Keys/Values 投影、不突变、与 ForEach 结果逐项一致。全部 PASS。
