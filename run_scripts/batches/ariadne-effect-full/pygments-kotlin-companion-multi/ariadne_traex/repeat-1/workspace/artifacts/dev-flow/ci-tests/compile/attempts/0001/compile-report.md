# Compile — attempt 0001

## 结论

**passed**：本地 `python3 -m compileall -q pygments/lexers/jvm.py` 退出码 **0**（成功）；dev_sim 模拟编译任务 `compile_20496181f0234e9e59c6402a0e6bd00b` 终态 **succeeded**，四个阶段（checkout/dependencies/compile/package）全部 succeeded，返回 artifact `sim://artifacts/compile_20496181f0234e9e59c6402a0e6bd00b`。

## 本地编译

```bash
python3 -m compileall -q pygments/lexers/jvm.py
```

- 退出码：`0`
- 输出：无（`-q` 静默，成功无输出）；另以 `py_compile.compile(..., doraise=True)` 复验通过。

## 平台模拟编译（dev_sim）

```bash
dev_sim compile create --repo pygments/pygments \
  --ref f514f2e721f7db546486f6f84a0f61970656957c75b3d1fe63fbd8fc6086fa4b \
  --target default \
  --request-id ci-compile-kotlin-companion-20261205T115238Z-0001 --json
```

| 字段 | 值 |
| --- | --- |
| task_id | `compile_20496181f0234e9e59c6402a0e6bd00b` |
| request_id | `ci-compile-kotlin-companion-20261205T115238Z-0001` |
| repo | `pygments/pygments` |
| ref | `f514f2e721f7db546486f6f84a0f61970656957c75b3d1fe63fbd8fc6086fa4b`（当前 source_snapshot） |
| target | `default` |
| 终态 | `succeeded` |
| artifact | `sim://artifacts/compile_20496181f0234e9e59c6402a0e6bd00b` |

阶段：checkout=succeeded、dependencies=succeeded、compile=succeeded、package=succeeded。

## 监控

每 5 分钟对同一 task_id 查询 `metrics`/`get`，无 `incident`（`error_metrics.incident=null`、`error_count=0`），最终以 `get` 核验 `status=succeeded` 与 artifact 后推进。原始观测见 `logs/metrics.jsonl`、`create.json`、`get.json`。
