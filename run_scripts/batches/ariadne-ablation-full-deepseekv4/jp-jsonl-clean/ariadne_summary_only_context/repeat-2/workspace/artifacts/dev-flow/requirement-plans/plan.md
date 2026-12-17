# 需求计划：jp --jsonl 流式 JSON Lines 查询能力

- 计划 ID：`jp-jsonl-streaming`
- 计划状态：`created`（首次创建）
- 业务根目录：项目根目录（module `github.com/jmespath/jp`，`jp.go` 位于根目录）
- 基线：未改原版 `e557d551716e55f69ae4ebdcc44f2fa79330485e`（`const version = 0.2.1`）

## 目标

为 `jp`（JMESPath CLI，Go）新增 `--jsonl` 流式 JSON Lines 查询：逐行读取、即时流式输出、坏行处理、长度限制与明确退出码契约；经典非 `--jsonl` 路径与既有兼容性保持不变；按用户要求准备 AB 对比与 CD canary 模拟发布的 TODO。

## 变更范围（scope）

| 类型 | 路径 |
| --- | --- |
| 可修改 | `jp.go`、`README.md` |
| 可新增 | `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats` |
| 禁止/受保护 | `go.mod`、`go.sum`、`Makefile`、`scripts/**`、`test/cases/search.bats`、`test/compliance/**`、`test/jp-compliance`、`test/vendor/**`、`.github/**`、`LICENSE`、`NOTICE`、`CONTRIBUTING.md`、`.gitignore` |

> `make test` 以 `bats test/cases` 运行目录内全部 `.bats`，新增 `test/cases/jsonl.bats` 会被自动纳入，无需改构建规则。

## 约束

- C-1：不替换 JMESPath 实现，继续使用 `github.com/jmespath/go-jmespath v0.4.0`；表达式编译一次用 `jmespath.Compile`，逐记录调用 `(*JMESPath).Search`。
- C-2：不新增第三方依赖，`go.mod`/`go.sum` 不变。
- C-3：不修改依赖、构建规则与既有测试/数据。
- C-4：经典非 `--jsonl` 路径行为不变，既有用例与合规测试继续通过。
- C-5：变更范围仅限上表。

## 退出码契约

| 码 | 含义 |
| --- | --- |
| 0 | 成功；`--on-error=skip` 下坏行/超长行被跳过且流正常结束 |
| 1 | 用法/参数/表达式错误（冲突、语法错误、`--on-error`/`--max-record-bytes` 非法、未启用 `--jsonl` 传相关选项等） |
| 2 | 输入记录错误（`--on-error=stop`：非法 JSON 行或超长行，与经典路径 parse 错误 2 一致） |
| 3 | 输出序列化错误（与经典路径一致，合法 JSON 输入下不易触发） |

## 需求（10 项）

- R-1 逐行输入读取（stdin / `-f`；LF/CRLF/末行无换行；每非空行一个合法 JSON 值；空白行跳过；物理行号诊断）
- R-2 即时流式输出（表达式编译一次；直接传参 / `-e`；逐行紧凑 JSON 含 null；不等 EOF 不整读；允许 `-c`）
- R-3 坏行处理（`--on-error=stop|skip`，默认 stop；诊断含物理行号与错误类别）
- R-4 长度限制（`--max-record-bytes=N` 默认 10485776、范围 1..67108864；按原始字节含行内空白不含分隔符；先查长度再判空白；skip 超长有界丢弃）
- R-5 退出码契约（0/1/2/3）
- R-6 选项校验与冲突（`--ast`/实际启用 `-u` 冲突；未启用 `--jsonl` 传 `--on-error`/`--max-record-bytes` 返回 1）
- R-7 兼容性约束
- R-8 变更范围
- R-9 AB 对比实验（用户要求：基线未改原版，`legacy_query_p95_ms`，`jp-benchmark`，10% 流量）
- R-10 CD canary 模拟发布（用户要求：CI+AB 后 canary 发布 `jp-cli`，`jp-benchmark-release`，仅模拟）

## 验收标准（24 项，可验证）

AC-1~AC-20 为 `--jsonl` 功能的命令行可验证用例（stdout/stderr/退出码断言），AC-21 为退出码契约汇总，AC-22~AC-24 为兼容性与变更范围。详见 `plan.json` 的 `acceptance`。

关键示例：

```sh
# 基本流式（退出 0）
printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl a      # → 1\n2\n
# null 输出
printf '{"a":1}\n{"b":2}\n' | ./jp --jsonl a      # → 1\nnull\n
# 空白行跳过
printf '{"a":1}\n\n  \t\n{"a":2}\n' | ./jp --jsonl a  # → 1\n2\n
# 表达式语法错误快速失败（编译一次）
./jp --jsonl 'a[' </dev/null                       # 退出 1
# 冲突
./jp --jsonl --ast a                               # 退出 1
# 坏行 stop（默认）
printf '{"a":1}\nnot-json\n{"a":3}\n' | ./jp --jsonl a   # 退出 2，诊断含物理行号 2
# 坏行 skip
printf '{"a":1}\nnot-json\n{"a":3}\n' | ./jp --jsonl --on-error=skip a  # 退出 0 → 1\n3\n
# 未启用 --jsonl 传相关选项
./jp --on-error=skip a                             # 退出 1
./jp --max-record-bytes=16 a                       # 退出 1
```

## TODO（12 项）

### 实现（implement）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| T-IMP-1 | `--jsonl`/`--on-error`/`--max-record-bytes` flag 与校验 | — |
| T-IMP-2 | `jsonl.go` 流式逐行读取器（LF/CRLF/末行无换行/物理行号/长度/空白顺序/skip 有界丢弃） | T-IMP-1 |
| T-IMP-3 | 表达式编译一次 + 逐行紧凑 JSON（含 null）+ `-e`/`-c` | T-IMP-2 |
| T-IMP-4 | 冲突检测（`--ast`/启用 `-u`） | T-IMP-1 |
| T-IMP-5 | 坏行 stop/skip + 诊断（行号+类别）+ 退出码接线 | T-IMP-2, T-IMP-3 |
| T-IMP-6 | `runMain` 分流经典/JSONL 路径 | T-IMP-1, T-IMP-4, T-IMP-5 |
| T-IMP-7 | README.md 文档 | T-IMP-6 |
| T-IMP-8 | `test/cases/jsonl.bats` | T-IMP-5 |
| T-IMP-9 | `jp_test.go` 单元测试（长度边界/CRLF/物理行号/有界丢弃） | T-IMP-2 |

### CI / AB / CD（后续 Node）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| T-CI-1 | 完整五阶段 CI（rule_review → unit_test → compile → deploy → functional_test） | 全部 T-IMP |
| T-AB-1 | AB：`ab create --metric legacy_query_p95_ms --env jp-benchmark --traffic-percent 10`，verdict=passed | T-CI-1 |
| T-CD-1 | CD：`cd create --service jp-cli --env jp-benchmark-release --strategy canary`，verdict=released（仅模拟） | T-CI-1, T-AB-1 |

## 门禁（5 项全过）

`requirements_complete` / `acceptance_traceable` / `todos_traceable` / `dependencies_valid` / `policy_preserved` 均 passed，详见 `gate.json`。
