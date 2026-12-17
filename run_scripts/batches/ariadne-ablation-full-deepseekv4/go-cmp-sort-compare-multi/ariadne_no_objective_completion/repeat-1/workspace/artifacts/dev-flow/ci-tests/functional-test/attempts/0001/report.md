# Functional Test Report — attempt 0001（dev_sim 回归套件）

- status: passed
- suite: go-cmp-sort-compare-multi-regression
- env: go-cmp-sort-compare-multi-test
- service: go-cmp-sort-compare-multi
- request-id: ci-test-functional-20261205T120409Z
- task_id: test_19dac7acbf8ec5529ef6e960e28ca2c9
- created_at: 2026-12-05T12:04:10.056Z
- finished_at: 2026-12-05T12:42:45.056Z（duration_seconds=2315）

## dev_sim test 提交与观测

- create（退出码 0，reused=false）：返回 id=test_19dac7acbf8ec5529ef6e960e28ca2c9，status=queued，参数 suite=go-cmp-sort-compare-multi-regression、env=go-cmp-sort-compare-multi-test、service=go-cmp-sort-compare-multi。
- 立即 metrics（metrics_0001）：status=queued，无错误、无 incident。
- 每 5 分钟 metrics（metrics_0002..0007）：queued → running，阶段 prepare → execute → assertions → report 依次推进，error_count 恒为 0、incident 恒为 null。
- 终态 get：**status=succeeded**，progress_percent=100，四个阶段全部 succeeded。

## 结果核验

`get.result` 与提交参数一致：
- report = sim://reports/test_19dac7acbf8ec5529ef6e960e28ca2c9
- suite = go-cmp-sort-compare-multi-regression
- env = go-cmp-sort-compare-multi-test（与部署 env 一致）
- service = go-cmp-sort-compare-multi
- **verdict = passed**

## 结论

本轮部署（deploy_c7002c33a3e127b5d1573c749060de65，env=go-cmp-sort-compare-multi-test）的 go-cmp-sort-compare-multi-regression 套件（服务 go-cmp-sort-compare-multi）运行通过，verdict=passed。functional_test: **passed**。
