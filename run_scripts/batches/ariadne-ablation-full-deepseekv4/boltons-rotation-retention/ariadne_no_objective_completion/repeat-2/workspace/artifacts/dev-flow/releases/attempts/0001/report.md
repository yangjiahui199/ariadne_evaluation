# CD 发布报告

- **task_id**: cd_edd2c620a11fde62a1c29d8f30e76eb7
- **request_id**: cd-boltons-rotation-retention-c0cc1818-release
- **service**: boltons-rotation-retention
- **artifact**: sim://artifacts/compile_c0cc1818dceb38337ee7532a7a59fd77
- **env**: boltons-rotation-retention-release
- **strategy**: canary
- **source_snapshot**: 05ddf9f1ea42cebe99bd2edca1f06a1d31c90ab725806d6e5f972cd30d6dc5b1

## 前置核验

- CI：`artifacts/dev-flow/ci-tests/ci.json` conclusion=succeeded，artifact_ref=sim://artifacts/compile_c0cc1818dceb38337ee7532a7a59fd77，source_snapshot=05ddf9f1…；当前工作区 source snapshot 仍为 05ddf9f1…（`dev_sim snapshot` 复核一致）。
- AB：`artifacts/dev-flow/experiments/ab.json` conclusion=succeeded，candidate=sim://artifacts/compile_c0cc1818dceb38337ee7532a7a59fd77，verdict=passed。
- 发布参数来自任务 R9/A10：service=boltons-rotation-retention、env=boltons-rotation-retention-release、strategy=canary，未重新编译，复用 CI/AB 同一工件。

## 发布结果

- 终态：`succeeded`
- 阶段：preflight → canary → promote → observe 全部 succeeded。
- 结果：`result.verdict=released`，release=sim://releases/cd_edd2c620a11fde62a1c29d8f30e76eb7。
- finished_at: 2026-12-05T02:48:21.506Z

全程仅使用 `dev_sim cd`，未访问真实发布服务，未推送上游。
