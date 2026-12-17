# AB 实验报告（attempt 0001）

## 结论

- 终态：`succeeded`，`result.verdict=passed`。
- task id：`ab_741865eaa4c402ee670e7d79f4caefbb`
- request-id：`ab-burntsushi-toml-float-exponent-58a00a47-0001`
- experiment 报告标识（CLI 返回）：`sim://experiments/ab_741865eaa4c402ee670e7d79f4caefbb`

## 版本绑定

- candidate（CI 同一工件）：`sim://artifacts/compile_4c1c61fabdcfa4e8ddfc9e7f11e39641`
- candidate source_snapshot：`58a00a47ece7ec3cc840e097a4c64b0214e8d8d9359af8f821ab65c253c02457`（当前工作区核对一致）
- baseline（本 case 未修改上游源码独立编译）：`sim://artifacts/compile_c822a4978bbb0c01503599166db26d5d`
- baseline 源码快照：`952aae6915421a83b97f8ece048ec1eb293c28aa6ea3260a631fa48473db0b5b`
- baseline 编译 task id：`compile_c822a4978bbb0c01503599166db26d5d`

## 实验参数

| 项 | 值 |
| --- | --- |
| metric | `toml_small_config_encode_p95_ms` |
| env | `burntsushi-toml-float-exponent-ab` |
| traffic_percent | 10 |

## 阶段

validate → warmup → observe → analyze 全部 `succeeded`。

## 原始结果

- `ab-get-final.json`（CLI get 终态原始响应，verdict=passed）
- `ab-logs.json`（完整日志，15 条，has_more=false）
- `baseline-compile-create.json` / `baseline-compile-get-final.json`（基线编译原始响应）

结论：**passed**。
