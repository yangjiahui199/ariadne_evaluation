完成。

本轮 requirement_plan 已按 seq 6（新增自动化回归）更新累计计划并核验通过：

- 新增需求 `req-cache-automated-regression`（缓存顺序 FIFO + 模拟 KeyError/RuntimeError 回归，unittest 可发现运行，不改写测试全局状态，不跳过旧用例/不放松断言/不用真实外部服务，本地 review + UT 收尾）。
- 新增 4 条验收（cache-order / simulated-errors / test-hygiene / unittest-green）、1 个 TODO（`todo-cache-automated-regression`）、1 条约束（`cstr-test-hygiene`）。
- `invalidated_nodes` 置为 `["implement","ci_test"]`；请求历史追加 seq 6；plan.json / plan.md / source-files.json / changes.jsonl / logs/analysis.md / input.json / gate.json 全部同步落盘，五项门禁 passed。
- 实测基线 `python3 -m unittest tests.test_parser tests.test_search` 通过：57 tests OK（skipped=1，为 test_search.py 既有条件跳过，非本需求引入），退出码 0。

固定结果已写入并核验：
`artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

AB/CD 均未要求（false），未执行编译/部署/功能测试/AB/CD。