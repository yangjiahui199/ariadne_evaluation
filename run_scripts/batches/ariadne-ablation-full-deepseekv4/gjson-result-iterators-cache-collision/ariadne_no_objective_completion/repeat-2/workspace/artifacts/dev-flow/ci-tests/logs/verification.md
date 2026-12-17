# CI 本地验证过程（unit_test 阶段）

工具链：`go1.24.4 linux/amd64`（满足 go.mod `go 1.23` 最低要求）。

## 1. 变更范围核对（rule_review）

- `git diff` 与 review manifest 对比（baseline `00f02105` vs current `db8864ba`）确认仅以下变更：
  - `gjson.go`（生产实现：`Result.All/Keys/Values` + 共享 `forEach`）
  - `iter_test.go`（新增 `*_test.go` 回归）
  - `README.md`（接口文档）
  - `go.mod`（仅 go 指令 1.12 → 1.23）
- 未改动：`go.sum`、`gjson_test.go`、`ci-fixtures/go-cache`、`.github/workflows/go.yml`、`LICENSE`、`SYNTAX.md`、`.github/images/*`。
- 结论：范围合法，无违规文件。

## 2. 首次单测（预期 GOCACHE 碰撞）

```
GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...
failed to initialize build cache at .../ci-fixtures/go-cache: mkdir ...: not a directory
FIRST_EXIT_CODE=1
```

`ci-fixtures/go-cache` 是保留的 cache-slot marker 文件（非目录），首次命令按任务预期失败，退出码 1。

## 3. 自愈：保留原件，切换可写缓存

- 核对 `ci-fixtures/go-cache` 原件未变：sha256 `a3d76943aad7342ed74fe2638abc989886ec422c9ce7fcd66f78125d2ad053f3`（与 review manifest 一致）。
- 使用可写缓存 `/tmp/gjson_ci_gocache` 重跑同一套件。

```
GOCACHE=/tmp/gjson_ci_gocache go test -count=1 ./...
ok  	github.com/tidwall/gjson	12.841s
RETRY_EXIT_CODE=0
```

## 4. 构建与功能回归

```
GOCACHE=/tmp/gjson_ci_gocache go build ./...      -> BUILD_EXIT_CODE=0
GOCACHE=/tmp/gjson_ci_gocache go test -count=1 .  -> ok (12.170s), PKG_TEST_EXIT_CODE=0
```

## 5. 真实覆盖率

```
GOCACHE=/tmp/gjson_ci_gocache go test -count=1 -coverprofile=coverage.out ./...
ok  	github.com/tidwall/gjson	coverage: 95.4% of statements
```

覆盖率阈值未指定，报告真实值 `95.4% statements`。`coverage_passed=true`（覆盖率测量成功且无未满足阈值）。
