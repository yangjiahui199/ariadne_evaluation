# requirement_plan 分析与门禁自检记录

- 生成时间：2026-12-05T09:51:34Z
- 计划动作：created（首次创建，`artifacts/dev-flow/requirement-plans/` 此前不存在）
- 计划 ID：`rp-humanize-distant-time-0001`

## 输入与前置核验

- 完整读取用户请求 `turn_mxa81vic_a03b206e67ee46ea9fdd464cec73cbf3`（turns.jsonl seq 1），无省略依赖，已逐字保存到 `input.json`。
- 主线前置：`artifacts/dev-flow/prepare/installation.json` 显示 `conclusion=succeeded`、CLI 与 Codex/Claude Code/TraeX 三处 skill `installed=true`、`cli.snapshot_supported=true`。前置满足，无需返回 `prepare_required`。
- 本 Node 无 `task_ref`/`prepared_ref`/`checkpoint_ref`，仅有 `task`，符合 input 契约。

## 根因分析（基于当前未修改源码）

- `src/humanize/time.py` `_abs_timedelta`（L55-67）：负 `timedelta` 用 `now - (now + delta)` 求绝对值；`delta = now - datetime.max`（约 -2,918,254 天）或极负 `timedelta`（如 -800,000 天）时 `now + delta` 越过 `datetime.min` → `OverflowError: date value out of range`。
- `_date_and_delta`（L84-86）：`timedelta` 分支 `date = now - value`；`value=timedelta(days=800000)` 时 `now - value` 越过 `datetime.min` → `OverflowError`（影响 `naturaltime(正大值)` 与 `precisedelta(±大值)`）。
- `naturaltime`（L302-303）：`future = date > now` 借 `date` 判断时态，对 `timedelta` 等价于 `value < 0`。

复现证据（freeze_time("2010-02-02")）：
- `naturaltime(dt.datetime.max)` → `OverflowError`
- `naturaltime(dt.timedelta(days=-800000))` → `OverflowError`
- `naturaltime(dt.timedelta(days=800000))` → `OverflowError`
- `precisedelta(dt.timedelta(days=-800000))` → `OverflowError`
- `precisedelta(dt.timedelta(days=800000))` → `OverflowError`
- `precisedelta(dt.timedelta(days=-300000))` == `'821 years, 10 months and 30 days'`（当前已通过，作回归保留）

## 门禁自检

### 1. requirements_complete — passed

累计有效需求覆盖用户请求全部语义，共 9 条：
- REQ-1..REQ-4：功能与兼容性 1-4。
- REQ-5/REQ-6：修改范围与本地验证。
- REQ-7：CI 模拟交付。
- REQ-8/REQ-9：AB/CD（用户明确要求，保留用户来源）。

### 2. acceptance_traceable — passed

9 条验收 AC-1..AC-9 均带 `requirement_ids`，逐条可追溯到 REQ-1..REQ-9；每条需求均有至少一条验收覆盖。验收含可执行断言与固定预期值。

### 3. todos_traceable — passed

5 条 TODO 均带 `stage`、`kind`、`requirement_ids`、`depends_on`、`completion_criteria`、`status`：
- TODO-IMP-1/2 → REQ-1..REQ-4（implement 阶段）
- TODO-CI-1 → REQ-5/6/7（ci_test 阶段）
- TODO-AB-1 → REQ-8（ab_validate 阶段）
- TODO-CD-1 → REQ-9（cd_release 阶段）
每条有工作的需求均映射到至少一条 TODO；AB/CD 仅因用户明确要求生成（REQ-8/REQ-9 的 source 指向用户请求）。

### 4. dependencies_valid — passed

TODO 依赖形成无环图，且所有 `depends_on` 引用的 ID 均存在：
- TODO-CI-1 → TODO-IMP-1, TODO-IMP-2
- TODO-AB-1 → TODO-CI-1
- TODO-CD-1 → TODO-CI-1, TODO-AB-1
无环、无悬空引用；阶段顺序符合主线 prepare → requirement_plan → implement → ci_test → ab_validate → cd_release。

### 5. policy_preserved — passed

- 修改范围：仅 `src/humanize/time.py` 与 `tests/test_time.py`（constraints.allowed_modify_paths）。
- 禁止文件：其他 `src/humanize/` 文件、`locale/`、其他测试、构建/依赖定义、`docs/` 等。
- 不从上游移植修复、不改构建/依赖、不删弱测试。
- 平台仅 `dev_sim`，不访问真实服务、不推送上游。
- AB/CD TODO 的用户来源已保留，未从能力清单或通用流程推断。

## 结论

五项门禁全部 `passed`，计划产物已落盘：
- `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`result.json`、`changes.jsonl`（空，created 无调整）。
