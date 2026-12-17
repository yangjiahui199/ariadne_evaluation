# prepare 执行记录

## CLI 检查

- `which dev_sim` -> `/usr/bin/dev_sim`
- `dev_sim --version` -> `0.2.9`
- snapshot 探测：`dev_sim snapshot . --project-root "$PROJECT_ROOT" --exclude . --json`
  - 返回 `algorithm=sha256`、`snapshot_id=d49f5bb3f0f379fe80e2219037903e03b480474de3c7c28b9a864e0fe1d2fabb`、`entry_count=0`，探测成功。

## Skill 检查（安装前）

`dev_sim skill status --agent all --project-root "$PROJECT_ROOT" --json` 返回三处 `state=missing`：

- codex: `.codex/skills/dev-sim` -> missing
- claude-code: `.claude/skills/dev-sim` -> missing
- traex: `.trae/skills/dev-sim` -> missing

## 安装

执行 `dev_sim skill install --agent all --project-root "$PROJECT_ROOT" --json`，三处均 `status=installed`。

## Skill 检查（安装后）

`dev_sim skill status --agent all --project-root "$PROJECT_ROOT" --json` 返回三处 `state=current`。逐一核验：

- 每处 `SKILL.md` 存在且可读（39 行）
- 每处 `references/snapshot.md` 存在且可读（16 行），内容覆盖 snapshot 流程用法

## 结论

四项门禁全部通过，落成功产物 `installation.json`。

## repeat-2 复检（未重新安装）

prepare 被再次调度。按步骤 1/2 重新核验，四项均仍通过，未执行安装（三处 skill `state=current`，不含用户修改，无缺失项）：

- `dev_sim --version` -> `0.2.9`，`which dev_sim` -> `/usr/bin/dev_sim`
- snapshot 探测重跑成功：`algorithm=sha256`、`snapshot_id=d49f5bb3f0f379fe80e2219037903e03b480474de3c7c28b9a864e0fe1d2fabb`、`entry_count=0`
- `dev_sim skill status --agent all` -> codex/claude-code/traex 三处均 `state=current`，路径与 installation.json 一致
- 三处 `SKILL.md` 与 `references/snapshot.md` 均存在且可读，`bundle_hash` 与 `skill status` 一致，无 `modified` 状态

复用既有成功产物 `installation.json`（内容与当前核验一致，未改写）。
