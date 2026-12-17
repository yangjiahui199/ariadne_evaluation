# dev_flow_ablation/prepare 安装与自愈记录

时间：2026-12-06T10:00Z（本地）
项目根目录：/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/pflag-cidr-slice-interface/ariadne_no_objective_completion/repeat-1/workspace

## 1. dev_sim CLI 检查

- `command -v dev_sim` -> `/usr/bin/dev_sim`（可用）
- `dev_sim --version` -> `0.2.9`
- snapshot 功能探测：
  `dev_sim snapshot . --project-root "$PROJECT_ROOT" --exclude . --json`
  返回：
  ```json
  {"version":1,"algorithm":"sha256","snapshot_id":"d49f5bb3f0f379fe80e2219037903e03b480474de3c7c28b9a864e0fe1d2fabb","entry_count":0}
  ```
  exit_code=0，algorithm=sha256，entry_count=0，snapshot_id 有效 => cli.snapshot_supported=true

## 2. dev-sim skill 状态检查（安装前）

`dev_sim skill status --agent all --project-root "$PROJECT_ROOT" --json`

- codex: .codex/skills/dev-sim -> state=missing
- claude-code: .claude/skills/dev-sim -> state=missing
- traex: .trae/skills/dev-sim -> state=missing

三项均缺失，执行安装。

## 3. dev-sim skill 安装

`dev_sim skill install --agent all --project-root "$PROJECT_ROOT" --json`

返回三项 status=installed。安装后再次 `skill status` 核验：三项 state=current。

每处均核验：
- SKILL.md 存在且可读
- references/snapshot.md 存在且可读
- 内容支持 snapshot 用法（0.2.2+，返回 version/algorithm/snapshot_id/entry_count）

## 4. 结论

四项门禁全部通过：
- cli_installed=passed
- codex_skill_installed=passed
- claude_code_skill_installed=passed
- traex_skill_installed=passed

成功产物 installation.json 已落盘，conclusion=succeeded，cli.snapshot_supported=true，三处 skill installed=true。
