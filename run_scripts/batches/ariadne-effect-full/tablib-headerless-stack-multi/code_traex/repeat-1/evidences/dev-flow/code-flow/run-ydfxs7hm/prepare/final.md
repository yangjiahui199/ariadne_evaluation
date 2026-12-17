完成。

prepare 阶段已按 `contracts/prepare/prompts/main.md` 重新核验并发布结果：

- **dev_sim CLI**：`/usr/bin/dev_sim`，版本 0.2.9，可运行（exit 0）。
- **snapshot 探测**：实际执行 `dev_sim snapshot . --project-root "$PROJECT_ROOT" --exclude . --json`，返回 `algorithm=sha256`、有效 `snapshot_id=d49f5bb3…`、`entry_count=0`，`snapshot_supported=true`。
- **三处 dev-sim skill**：`dev_sim skill status` 显示 codex / claude-code / traex 均为 `current`；逐一核验 `.codex/.claude/.trae` 下 `SKILL.md` 与 `references/snapshot.md` 均存在且可读。
- 已刷新 `cli-check.json`、`skill-check.json`、`gate.json`（四项均 `passed`）并追加 `logs/install.log`；`installation.json` 复用且与当前状态一致（`conclusion=succeeded`、`snapshot_supported=true`、三 skill `installed=true`）。
- 门禁文件 `artifacts/dev-flow/prepare/result.json` 已原子写入 `{"conclusion": "succeeded"}` 并校验通过。

未运行其他 Node，也未执行业务 review/UT（属 ci_test 节点职责，prepare 不读取业务任务）。