# implement 实现记录

- 时间（UTC）：2026-12-04T12:21:04Z
- 计划：artifacts/dev-flow/requirement-plans/plan.json（plan_id=go-homedir-expand-panic-fix）
- 前置：prepare succeeded（cli.snapshot_supported=true）、requirement_plan gate passed=true
- 实现 TODO：T1（homedir.go Expand）、T2（homedir_test.go 用例）

## T1 变更（homedir.go）

Expand 增加长度判断：
- `len(path) == 0` → 返回 `("", nil)`（原样，无 panic）。
- `path[0] != '~'` → 原样返回（覆盖单字符非 `~` 与非 `~` 开头普通路径）。
- `len(path) == 1`（即单独 `~`）→ 返回 `(Dir(), nil)`，不依赖其后还有字符。
- `path[1]` 为 `/` 或 `\` → 保持既有 `dir + path[1:]` 展开。
- 其他（`~other`）→ 返回既有错误 `cannot expand user-specific home dir`。

未修改 Dir/dirUnix/dirWindows 及任何依赖、构建配置。

## T2 变更（homedir_test.go）

TestExpand 增补用例：`""`、`"x"`、`"~"`、`"~\\foo"`、`"~other/foo"`，与既有 `/foo`、`~/foo`、`~foo/foo` 一并覆盖 A1-A6。

## 快照

- source_snapshot：364e5d0706fbf9179ae404adae1124805e09b09738b085870ce496d073a854e9
- test_snapshot：692509ccd885a81009889485803fd2d2e145e376669f6700d1d009a1dd1fdf72
- review_snapshot：fda6e3bf3dbd095cd6802920846e50f347f19e1552fed947721229ccc459a874
- 基线：artifacts/dev-flow/worktree/baseline.json（review_snapshot=4b48b1a97faed863a867d3f7eab8e081a0e5a981857a2b9733e256ab1757f227）

review 基线 vs 改动后 manifest：仅 homedir.go 与 homedir_test.go 变化，其余（LICENSE/README/ci-fixtures/coverage.out/retained.txt）一致。

## 本地验证边界

本 Node 不执行构建或测试（构建/测试属 ci_test 阶段）；仅核验代码与测试修改本身覆盖 A1-A6 的主要正常与边界行为。
