# AB 实验原始结果

- 实验 task_id: `ab_bef1ddd63a04dd64dc77c3900408ed94`
- request_id: `ab-numeric-range-small-equality-1796493828`
- 实验标识: `sim://experiments/ab_bef1ddd63a04dd64dc77c3900408ed94`

## 参数

| 项 | 值 |
| --- | --- |
| baseline | `sim://artifacts/compile_048c3b4cc5d0588c8437c2fa73558136` |
| candidate | `sim://artifacts/compile_5c354ec461e5dd42e9ed84ee5909cf85` |
| metric | `numeric_range_small_equality_p95_ms` |
| env | `more-itertools-large-range-ab` |
| traffic_percent | `10` |

## 基线构建

- 基线源码快照: `176eb2354fe2b3a0ca067f6c48196dcab35dbb93e7e72895f889f89abfbfa045`（git HEAD `1c998323 Benchmark baseline` 的 `more_itertools + pyproject.toml + setup.cfg`）
- 基线编译 task_id: `compile_048c3b4cc5d0588c8437c2fa73558136`
- 基线编译 request_id: `ab-baseline-compile-176eb235-1796491484`
- 基线编译状态: `succeeded`

## 终态（dev_sim ab get）

```json
{
  "status": "succeeded",
  "progress_percent": 100,
  "result": {
    "simulated": true,
    "report": "sim://experiments/ab_bef1ddd63a04dd64dc77c3900408ed94",
    "baseline": "sim://artifacts/compile_048c3b4cc5d0588c8437c2fa73558136",
    "candidate": "sim://artifacts/compile_5c354ec461e5dd42e9ed84ee5909cf85",
    "metric": "numeric_range_small_equality_p95_ms",
    "env": "more-itertools-large-range-ab",
    "traffic_percent": 10,
    "verdict": "passed"
  }
}
```

四阶段 validate / warmup / observe / analyze 均 `succeeded`。
