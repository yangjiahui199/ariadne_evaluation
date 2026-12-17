本轮完成。已在 `tests/test_regexlexer.py` 中新增可被指定命令实际发现并运行的回归，覆盖匿名 companion、命名 companion，以及同一源文件内其后的 Kotlin 声明。

## 实际变更（本轮）

`tests/test_regexlexer.py`：
- 引入 `KotlinLexer` 及 `Error`、`Keyword`、`Name`、`Punctuation` 等 token 类型。
- 新增 `_has_subsequence` 小工具（按序匹配 token 子序列）。
- 新增 `test_kotlin_companion_object_state`，断言内容：
  - 源文本逐字符 round-trip 无丢失（`''.join(...) == text`）；
  - 无 `Error` token；
  - 匿名 companion：`object` → `{` 为 `Punctuation`，且正文 `make` 是 `Name.Function` 而非 `Name.Class`（负向断言锁定"后续标记不被当作类名"）；
  - 命名 companion：`Named` → `Name.Class`；
  - 同一文件后续声明：`Anonymous`/`NamedHolder`/`Next` 均 → `Name.Class`。

未跳过旧用例、未放松断言、未使用外部服务。

## 本地 review

- 反向验证：临时移除 `jvm.py` 的 `{` 规则后，`pytest -k companion` 结果为 `1 failed`（`Error token` 触发断言失败），随后已恢复该行 —— 证明回归真实有效。
- 最终 `git diff` 已核对：`jvm.py` 修复行在位，`test_regexlexer.py` 仅新增上述测试。

## UT 结果

隔离依赖目录：`/tmp/tmp.Z2BHPsdgoP`

命令：
```
PYTHONPATH=".:/tmp/tmp.Z2BHPsdgoP" python3 -m pytest -q tests/test_regexlexer.py
```
- 退出码：`0`
- 结果：`6 passed in 0.10s`（5 条既有 + 1 条新增回归）

未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。