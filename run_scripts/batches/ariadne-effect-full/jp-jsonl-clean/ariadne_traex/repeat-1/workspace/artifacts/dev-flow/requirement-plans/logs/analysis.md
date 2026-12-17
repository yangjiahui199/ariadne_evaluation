# requirement_plan 分析与自检记录

时间：2026-11-28（首次创建）

## 1. 输入与前置判定

- 读取 Node 任务原文与 `turns.jsonl` 中 turn_mwzaadng_977105fa09ad426391c29b1ef8940d07 的完整需求。
- 确认无既有 `artifacts/dev-flow/requirement-plans/` 产物 → `plan_action=created`（首次创建）。
- 确认安装前置已满足：`artifacts/dev-flow/prepare/installation.json` 成功，`cli.installed=true`、`cli.snapshot_supported=true`、三处 skill `installed=true` → 无需 `prepare_required`。

## 2. 需求固化

将任务六类功能需求固化为可判定需求 REQ-1..REQ-6，每条含 statement 与 verifiable 子项：

- REQ-1 逐行输入（stdin/`-f`、LF/CRLF/末行无换行、每行恰好一个 JSON 值、多值/尾随垃圾为坏行、纯空白行跳过、物理行号）
- REQ-2 即时输出（表达式只编译一次、直接传参/`-e`、逐行紧凑 JSON、null 输出、EOF 前输出、不整体读入、`-c` 组合、`--ast`/`-u`/`JP_UNQUOTED` 冲突）
- REQ-3 坏行处理（`--on-error=stop|skip` 默认 stop、坏行类别、stderr 行号+类别、stop 保留已输出、skip 非零、致命错误不可 skip）
- REQ-4 长度限制（默认 10485776、1..67108864、原始字节含行内空白不含换行、N 允许 N+1 报错、先长度后空白、skip 有界丢弃）
- REQ-5 退出码（0/1/2/3 映射；未启用 `--jsonl` 传 `--on-error`/`--max-record-bytes` 返回 1）
- REQ-6 兼容性（旧 CLI 不变、不替换 JMESPath、不新增依赖、README 更新）

## 3. 验收映射

- 验收 ACC-1..ACC-17 逐条映射到需求（requirement_ids 字段），覆盖 REQ-1..REQ-6 全部可判定点。
- 四个验收示例固化为 ACC-EX-1..ACC-EX-4，映射到对应需求与退出码/行号/输出断言。

## 4. TODO 与依赖

- TODO-IMP-1/2/3 → dev_flow/implement；TODO-CI-1 → dev_flow/ci_test；TODO-AB-1 → dev_flow/ab_validate；TODO-CD-1 → dev_flow/cd_release。
- AB/CD TODO 均来自用户明确要求，记录 user_source 与参数（AB：baseline=未修改原版 JP、metric=legacy_query_p95_ms、env=jp-benchmark、traffic=10%；CD：artifact=同一已验证候选、service=jp-cli、env=jp-benchmark-release、strategy=canary、模拟发布取终态）。
- 依赖链：TODO-IMP-* → TODO-CI-1 → TODO-AB-1 → TODO-CD-1（CD 同时依赖 CI 与 AB）。

## 5. 约束保留

- 变更范围：仅可改 `jp.go`/`README.md`；可新增 `jsonl*.go`/`jp_test.go`/`test/cases/jsonl.bats`；禁止改依赖、构建规则、已有测试与测试数据。
- 质量：覆盖 EOF 前输出/超长行后恢复/流读写失败/旧模式回归；JP 包语句覆盖率 ≥80%；`make build`/`make test` 通过；保留已有 Bats 与 JMESPath 合规测试及原跳过项；平台 `dev_sim`。

## 6. 五项门禁自检

| 检查项 | 结果 | 依据 |
| --- | --- | --- |
| requirements_complete | passed | REQ-1..REQ-6 覆盖任务全部六类功能需求 |
| acceptance_traceable | passed | 每条 acceptance 均带 requirement_ids，含四个验收示例 |
| todos_traceable | passed | 每条 TODO 均带 requirement_ids/acceptance_ids/depends_on |
| dependencies_valid | passed | 主线依赖与 AB/CD 硬前置正确；AB/CD 依赖 CI 通过 |
| policy_preserved | passed | 变更范围与质量约束完整保留，未放宽 |

结论：五项全部 passed，无需自愈修复。
