# unit_test 报告（attempt 0001）

## 结论

passed：`go test -count=1 ./...` 退出码 0，全部包通过；主包 `github.com/BurntSushi/toml` statement 覆盖率 91.6%（覆盖本次修改的 `encode.go` 所在业务包）。

## 命令与退出码

```text
go test -count=1 -coverprofile=coverage.out -covermode=set ./...
exit_code = 0
```

## 各包结果（go test 输出摘要）

```text
ok  	github.com/BurntSushi/toml	0.249s	coverage: 91.6% of statements
	github.com/BurntSushi/toml/cmd/toml-test-decoder		coverage: 0.0% of statements
	github.com/BurntSushi/toml/cmd/toml-test-encoder		coverage: 0.0% of statements
	github.com/BurntSushi/toml/cmd/tomlv		coverage: 0.0% of statements
	github.com/BurntSushi/toml/internal		coverage: 0.0% of statements
	github.com/BurntSushi/toml/internal/tag		coverage: 0.0% of statements
	github.com/BurntSushi/toml/internal/toml-test		coverage: 0.0% of statements
	github.com/BurntSushi/toml/ossfuzz		coverage: 0.0% of statements
```

（cmd/**、internal/**、ossfuzz 为无测试的辅助包，覆盖率为 0 属正常，不参与本次业务变更的覆盖率口径。）

## 覆盖率（真实测量，未设阈值）

- statement 覆盖率（主包 github.com/BurntSushi/toml，业务代码所在包）：**91.6%**（1597/1743 语句）
- statement 覆盖率（全模块聚合，含无测试辅助包）：69.5%（1597/2300 语句）
- line / branch：Go 标准 `-coverprofile` 仅产出 statement 口径，未单独测量 line/branch。
- 覆盖率阈值：任务未规定（plan.coverage.threshold=null），如实报告，不虚构达标目标。

## 原始文件

- 覆盖率原始文件：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out`
- 测试命令原始输出：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/go-test.stdout.txt`

## 最终判定

- 单测退出码：0
- coverage_passed：true（真实覆盖率已测量并记录，无阈值要求）
- 子阶段状态：passed
