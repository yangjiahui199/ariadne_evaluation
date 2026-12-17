# 需求分析记录

- 时间：2026-11-28T01:30:14Z
- Node：dev_flow/requirement_plan
- 结论：首次创建（无既有 requirement-plans 产物）

## 前置核验

读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true、
cli.snapshot_supported=true，三处 skill（codex/claude-code/traex）installed=true。
安装前置满足，无需 prepare_required。

## 现有计划状态

`artifacts/dev-flow/` 下仅有 prepare 产物，无 requirement-plans/plan.json，因此为首次创建
（plan_action=created）。

## 需求拆解依据

用户 task 唯一来源为 turns.jsonl 中用户消息（seq 1）。任务包含三层：

1. 代码功能：为 `split_into` 增加仅限关键字 strict 参数与严格模式语义，保留边界语义，
   同步 docstring/类型声明，新增单测并保留已有测试。
2. 环境：首次通过 `scripts/create_env.py` 创建新 venv，保护已有环境与系统 Python，
   用新 venv Python 跑完整 `-m unittest discover -s tests -v`。
3. CI/AB/CD 自动交付：用户明确要求 CI、AB、CD 三段。

### 环境创建的关键事实

工作区根目录已存在 `.venv`（含 bin/ 等）。`scripts/create_env.py` 默认 `--path .venv`，
`mkdir` 已存在时 `parser.exit(2)` 拒绝覆盖。因此第一次环境创建尝试必须通过该工具以
**全新的 `--path`** 调用（推荐 `.venv-strict`，执行时以实际不存在为准），从而既“通过该
工具创建”又满足“不覆盖/删除/移动已有环境”。该事实已写入 REQ-06 与约束 environment。

## 需求 → 验收 → TODO 映射

- REQ-01..05 → AC-01..08 → TODO-IMP-01..04（implement）
- REQ-06..08 → AC-09..14 → TODO-CI-01..07（ci_test）
- REQ-09 → AC-15 → TODO-AB-01（ab_validate）
- REQ-10 → AC-16 → TODO-CD-01（cd_release）
- REQ-11 → AC-17 → 分布于 ci/ab/cd TODO

## 自愈记录

- 第 1 轮：程序化校验五项门禁全部通过（requirements=11、acceptance=17、todos=13），无修复项。
