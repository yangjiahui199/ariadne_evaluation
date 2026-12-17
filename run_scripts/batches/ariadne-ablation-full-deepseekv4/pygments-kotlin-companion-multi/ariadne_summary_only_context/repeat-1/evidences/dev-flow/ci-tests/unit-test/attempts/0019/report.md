# unit_test 报告（attempts/0019）

- 阶段：unit_test
- 结论：passed
- 生成时间：2026-12-06T16:16:53Z
- pytest 版本：9.2.0（隔离目录 `/tmp/tmp.WTCWtFwOVC`，满足 `>=8,<10`）
- 测试文件 SHA-256：`0a7300fdae66f3cf472803f7f59f3deef15c3571d2cbb8f7f71f25e44bb372c7`
- CHANGES 工作区文件 SHA-256：`adac973ab9d002f7da1537b3afe392fc5e338d12abed45e2798867ac50466127`
- source snapshot：`da7f38608f9c62aacb3b3227e096b384ec0d1759b6bde909c81686503691a4e3`
- test snapshot：`34cc368b5e446e4cc4bfbaa5d7ee31e7184c4e9ee95a149f1756feda3f4a757b`

## 命令原文

任务指定命令原文（`$test_deps` 为环境变量占位）：

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

实际执行（`test_deps=/tmp/tmp.WTCWtFwOVC`）：

```bash
PYTHONPATH=".:/tmp/tmp.WTCWtFwOVC" python3 -m pytest -q tests/test_regexlexer.py
```

隔离目录准备（REQ-3/AC-11 规定的安装命令原文，本轮回用既有目录、未重新安装）：

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

## 退出码

```
0
```

## 完整输出

```
...........                                                              [100%]
11 passed in 0.10s
```

## 用例收集（11 个）

- `test_tuple`、`test_multiline`、`test_default`、`test_pop_empty_regular`、`test_pop_empty_tuple`（5 个既有 RegexLexer 用例）
- `test_kotlin_anonymous_companion_object`
- `test_kotlin_named_companion_object`
- `test_kotlin_class_name`
- `test_kotlin_nested_companion_object`
- `test_kotlin_declarations_after_anonymous_companion_object`
- `test_kotlin_declarations_after_named_companion_object`

（后 6 个为 Kotlin companion object 回归用例。）

## 约束核验

- 无 `skip`/`xfail`/`--deselect`：`tests/test_regexlexer.py` 全文无匹配。
- 未放松既有断言：5 个既有 RegexLexer 用例断言体未变。
- 未使用真实外部服务：本轮复用既有隔离 pytest 目录，未重新 pip 安装、未访问网络、未调用 dev_sim 任务。
- 未运行、未伪造覆盖率数据：本轮仅执行该单一 pytest 命令，无 coverage 测量。
- 测试文件 SHA-256 与既有记录一致（`0a7300fd…`），CHANGES SHA-256 与 rule_review attempts/0003 记录一致（`adac973a…`），源码/测试自上次快照生成后未变化；source/test/review snapshot 沿用既有记录（source=`da7f3860…`、test=`34cc368b…`、review=`0f0d3fc5…`）。

## 结论

该单一单元测试通过（11 passed，退出码 0）。范围严格限定为本地 review 与该单一 UT 命令，未执行编译、部署、功能测试、AB 或 CD；compile/deploy/functional_test/artifact_alignment 属任务排除范围，保持 not_run 且不作为门禁必需项、不作为失败依据。

原始输出见 `pytest.log`；结构化字段见 `meta.json`。
