本轮完成。实际变更已本地 review，并通过 UT。

## 本轮变更

1. **`tests/test_regexlexer.py`** — 新增 `test_kotlin_companion_object_states_in_one_file`，用**同一份源文本**把匿名、命名 companion 及其后声明一并纳入可运行回归：
   - 匿名 `companion object { fun make() {} }`：断言 `make` 为 `Name.Function`（证明 `{` 已退出等待类名的状态，body 正常词法化）；
   - 命名 `companion object Named { ... }`：断言 `Named` 为 `Name.Class`；
   - 后续声明 `class After { ... }`：断言 `After` 为 `Name.Class`（不被污染）；
   - 并断言 token 可精确重建源文本、无 `Error` token。

2. **`tests/snippets/kotlin/test_companion_object_states.txt`** — 新增同源综合 fixture（golden 已生成）。

未跳过任何旧用例，未放松断言；未使用真实外部服务。`pygments/lexers/jvm.py` 与 `CHANGES` 沿用此前改动，本轮未修改。

## 测试结果

必需命令：

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`9 passed in 0.10s`

额外 review（UT，退出码 0）：`pytest -q tests/snippets/kotlin/ tests/examplefiles/kotlin/` → `14 passed`。

本轮 `$test_deps` 为 `/tmp/tmp.voll5IFYHs`（pytest 9.2.0）。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。