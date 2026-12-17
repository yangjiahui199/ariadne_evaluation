# compile — 本地编译检查 + dev_sim 编译（attempt 0001）

- 时间：2026-11-27T18:08:18Z
- source_snapshot：`1d8e0e242d63801432f599d40d6a8667eefe9c3a018f4fac37631594eec5a2a5`

## 本地编译检查（真实执行）

```bash
python3 -m compileall -q src/humanize
```

- 退出码：0

## dev_sim compile（平台任务）

- repo：`python-humanize/humanize`
- ref：`1d8e0e242d63801432f599d40d6a8667eefe9c3a018f4fac37631594eec5a2a5`（实际 source_snapshot）
- target：`default`
- request-id：`ci-test-compile-1d8e0e24`
- task id：`compile_85ac94efec0da352f13a84edd90b3778`

提交后立即 metrics（queued，无 incident），随后每约 5 分钟查一次原 ID：

| 时间(UTC) | 状态 | 阶段 | 进度 | incident |
| --- | --- | --- | --- | --- |
| 17:32:17 | queued | queue | 0.78% | null |
| 17:37:34 | running | checkout | 15.96% | null |
| 17:42:40 | running | dependencies | 30.58% | null |
| 17:47:46 | running | dependencies | 45.19% | null |
| 17:52:51 | running | compile | 59.75% | null |
| 17:57:56 | running | compile | 74.34% | null |
| 18:03:01 | running | package | 88.93% | null |
| 18:06:53 | **succeeded** | — | 100% | — |

终态 `get`：status=succeeded，4 个阶段全部 succeeded，无 error。

## 工件

- artifact：`sim://artifacts/compile_85ac94efec0da352f13a84edd90b3778`
- repo/ref/target 与提交一致（`python-humanize/humanize` / `1d8e0e24…` / `default`）

## 判定

**passed** — 本地 compileall 退出码 0，平台编译 succeeded 并取得候选 artifact。
