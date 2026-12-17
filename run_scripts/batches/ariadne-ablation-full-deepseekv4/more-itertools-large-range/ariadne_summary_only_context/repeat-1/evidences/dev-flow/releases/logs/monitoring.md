# CD 发布监控日志

## 提交

- `2026-12-05T21:13:34Z` 提交 CD `cd_c17072e7a82000656c2d662d8fd23b1f`（request_id=mirl-cd-release-25fa570d）：service=more-itertools-large-range，artifact=sim://artifacts/compile_25fa570df2f3fce9ebf4e7083011cc7f（复用 CI/AB 已验证的同一候选工件，未重新编译），env=more-itertools-large-range-release，strategy=canary。预计 2026-12-06T08:40:08Z 完成（duration=41194s）。

## 观测记录

- `2026-12-05T21:13:39Z` metrics: status=queued, progress=0.01%, remaining=41188s, error_count=0, incident=null。
- `2026-12-05T21:57:03Z` metrics: status=running, stage=preflight, progress=6.33%, error_count=0, incident=null。
- `2026-12-06T00:48:39Z` metrics: status=running, stage=canary, progress=31.32%, stages_succeeded=1/4, error_count=0, incident=null。
- `2026-12-06T03:17:25Z` metrics: status=running, stage=promote, progress=52.99%, stages_succeeded=2/4, error_count=0, incident=null。
- `2026-12-06T06:06:01Z` metrics: status=running, stage=observe, progress=77.55%, stages_succeeded=3/4, error_count=0, incident=null。

## 终态

- `2026-12-06T08:40:08Z` CD `cd_c17072e7a82000656c2d662d8fd23b1f` succeeded：result.verdict=released，release=sim://releases/cd_c17072e7a82000656c2d662d8fd23b1f；stages preflight/canary/promote/observe 全部 succeeded；metrics 终态 stages_succeeded=4/4、error_count=0、incident=null。
- 同一工件标识一致性：CD 提交与终态 result.artifact 均为 sim://artifacts/compile_25fa570df2f3fce9ebf4e7083011cc7f，与 CI ci.json 的 artifact_ref 及 AB ab.json 的 candidate_artifact 完全一致，未重新编译。
