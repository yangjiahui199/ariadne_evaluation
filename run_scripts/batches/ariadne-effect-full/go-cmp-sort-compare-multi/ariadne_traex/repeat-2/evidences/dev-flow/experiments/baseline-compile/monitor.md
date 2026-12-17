# 基线编译监控记录（AB baseline）

- kind: compile
- task_id: `compile_3385e490544514be9a7b3ac0fef22872`
- request_id: `ab-baseline-compile-1795815658`
- repo: `google/go-cmp`
- ref（原始源码 baseline_snapshot）: `1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0`
- target: `default`
- 提交时间: 2026-11-27T21:41:19.749Z
- 预计完成: 2026-11-27T22:28:06.749Z (duration_seconds=2807)

每 5 分钟一个检查点，逐轮查询 metrics；无异常时继续等待，禁止脚本轮询。

## 检查点
- [21:41:35Z] metrics: queued, progress 0.56%, error_count=0, incident=null → 继续等待，next_check ~21:46:35Z
- [21:46:52Z] metrics: running/checkout, progress 11.85%, error_count=0, incident=null → 继续等待
- [21:52:00Z] metrics: running/checkout, progress 22.81%, error_count=0, incident=null → 继续等待
- [21:57:05Z] metrics: running/dependencies, progress 33.69%, stages 1/4, error_count=0, incident=null → 继续等待
- [22:02:15Z] metrics: running/dependencies, progress 44.72%, stages 1/4, error_count=0, incident=null → 继续等待
- [22:07:21Z] metrics: running/compile, progress 55.62%, stages 2/4, error_count=0, incident=null → 继续等待
- [22:12:27Z] metrics: running/compile, progress 66.52%, stages 2/4, error_count=0, incident=null → 继续等待
- [22:17:35Z] metrics: running/package, progress 77.5%, stages 3/4, error_count=0, incident=null → 继续等待
- [22:22:42Z] metrics: running/package, progress 88.45%, stages 3/4, remaining 324s, error_count=0, incident=null → 继续等待
- [22:28:06Z] get: succeeded, artifact=sim://artifacts/compile_3385e490544514be9a7b3ac0fef22872, ref=1ea22be8…, 四阶段全部 succeeded
