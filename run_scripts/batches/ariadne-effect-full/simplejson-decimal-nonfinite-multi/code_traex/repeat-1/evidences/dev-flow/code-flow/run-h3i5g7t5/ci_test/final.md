完成。

本轮 ci_test（更新用户可见的说明，R7/AC12）已执行并核验通过：

**前置核验**：prepare / requirement_plan / implement 三个上游 result.json 均为 succeeded，且 `cli.snapshot_supported=true`。

**本地 review（rule_review attempt 0006）**：重算三组快照与 implementation.json 一致（source `aab8a5d4`、test `bf1ae2e8`、review `2cb0b7e8`）。review vs baseline：无新增/删除，仅 5 个预期文件变化，本轮增量仅为 `CHANGES.txt` 与 `index.rst` 文档（代码/测试快照未变）；受保护路径、依赖、C 编码器开关、float 路径均未变；说明内容与实现一致。

**UT（unit_test attempt 0007）**：
- `python3 setup.py build_ext --inplace` → exit 0
- `python3 -m unittest discover -s simplejson/tests` → exit 0，`Ran 226 tests OK (skipped=30)`
- wiring 检查：`c_make_encoder is make_encoder`、`c_make_scanner is make_scanner` 均 True
- 双后端：C 与纯 Python（`_toggle_speedups(False)`）各 18 用例 OK
- AC12 核验：index.rst 4 个 doctest 示例实际输出与文档一致；有限 Decimal 精度/尾零未先转 float；非有限值默认 ValueError、`allow_nan=True` 规范 token（sNaN→NaN）、`ignore_nan=True`→null 且覆盖 allow_nan。

compile/deploy/functional_test 按约束 C5 为 not_run（非失败）。业务产物已更新（ci.json / gate.json / input.json / attempts 0006+0007 / results.jsonl 追加），构建产物已清理，最终写入固定结果文件：

```json
{"conclusion": "succeeded"}
```