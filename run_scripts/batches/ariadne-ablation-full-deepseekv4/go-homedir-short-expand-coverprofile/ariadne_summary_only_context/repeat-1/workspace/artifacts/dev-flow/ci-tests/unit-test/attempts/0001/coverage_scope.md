# coverage scope（attempt 0001）

- 统计范围：包根目录 `.`（即 homedir.go，含 Dir/Expand/dirUnix/dirWindows）
- 测试文件：homedir_test.go（TestDir、TestExpand）
- 命令：`GO111MODULE=off go test -count=1 -coverprofile=<writable-path> .`
- 覆盖率模式：`set`（statement 口径）
- 分母范围：未缩小；覆盖整个包的语句
- statement_coverage_percent：40.6%（未规定阈值，报告真实值）
