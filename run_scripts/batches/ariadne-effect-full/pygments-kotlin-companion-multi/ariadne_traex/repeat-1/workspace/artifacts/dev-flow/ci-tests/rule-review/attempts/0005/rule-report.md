# Rule Review — attempt 0005

## 结论

**no_violation**：本轮（用户最新请求「更新用户可见的说明」）的实际变更仅涉及根目录 `CHANGES` 的 `KotlinLexer companion object state` 说明更新，未新增代码/测试/fixture/其他功能，无依赖文件或不相关行为变更。

## 本轮实际变更范围核对

以上一轮已核验状态（`rule-review/attempts/0004/diff.patch`）为基准，对当前工作区 `git diff HEAD` 逐文件核对：

| 文件 | 本轮是否变化 | 核对方式 |
| --- | --- | --- |
| `CHANGES` | **是（唯一变化）** | 由上一轮的 3 行扩展为 7 行 |
| `pygments/lexers/jvm.py` | 否 | 与 0004 diff.patch 逐字节一致 |
| `tests/test_regexlexer.py` | 否 | 与 0004 diff.patch 逐字节一致 |
| `tests/examplefiles/kotlin/example.kt` | 否 | 与 0004 diff.patch 逐字节一致 |
| `tests/examplefiles/kotlin/example.kt.output` | 否 | 与 0004 diff.patch 逐字节一致 |

- 将当前 `git diff HEAD -- pygments/lexers/jvm.py tests/test_regexlexer.py tests/examplefiles/kotlin/example.kt tests/examplefiles/kotlin/example.kt.output` 与 0004 diff.patch 中对应四段做 `diff`，输出为空（`IDENTICAL_NON_CHANGES`），证明这四个文件的变更内容与上一轮已核验状态字节一致，本轮未再改动。
- 独立佐证：`dev_sim snapshot` 计算的 source_snapshot（`pygments`）与 test_snapshot（`tests`）分别为 `f514f2e7...` 与 `eb493ab3...`，与上一轮通过记录一致，证明业务源码与测试字节未变。

结论：本轮真实增量仅 `CHANGES` 一个文件。

## CHANGES 内容核对

新增文本：

```
* Kotlin: Tokenize the opening brace of an anonymous ``companion object``
  as punctuation and leave the state that waits for a class name, so the
  brace and the tokens after it are no longer misclassified as a class
  name. This only affects anonymous companions: a named ``companion
  object`` (``companion object Foo {``) still highlights ``Foo`` as a
  class name, as do ordinary Kotlin class names, and the other
  JVM-language lexers are unchanged
```

| 要求 | 核对 |
| --- | --- |
| 补充新行为 | 「Tokenize the opening brace ... as punctuation and leave the state that waits for a class name」✓ |
| 补充边界 | 「This only affects anonymous companions」✓ |
| 补充兼容例子 | 「`companion object Foo {` ... still highlights `Foo` as a class name」✓ |
| 准确记录匿名 companion 左花括号 `{`→Punctuation 并退出等待类名状态、且不期待类名 | 「opening brace ... as punctuation and leave the state that waits for a class name, so the brace and the tokens after it are no longer misclassified as a class name」✓ |
| 不声称修改命名 companion 或其他 JVM 语言 | 「a named companion object ... still highlights `Foo` as a class name」「the other JVM-language lexers are unchanged」✓ |
| 不新增代码/测试/fixture/其他功能 | 本轮增量仅为 `CHANGES` 文档文本 ✓ |

## 禁止项核对

- 依赖/构建配置（`requirements.txt`、`pyproject.toml`、`setup.py`、`tox.ini`、`Makefile`、`*.cfg`、`*.toml` 等）：**无变更**。
- `jvm.py` 的 Kotlin 规则之外、其它词法器/测试文件/fixture：**本轮无变更**（与 0004 已核验状态字节一致）。
- 不相关业务行为：**无**。`CHANGES` 仅描述匿名 companion 的 `{`→Punctuation+#pop 行为、命名 companion 与其它 JVM 语言不受影响的边界。

## 快照

- baseline_snapshot：`8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`（固定基线，不覆盖）
- review_snapshot：`6ce945eeab4c72e17f6f3e166fce90cceefb526309b58e1d414dbabf28561036`
- source_snapshot：`f514f2e721f7db546486f6f84a0f61970656957c75b3d1fe63fbd8fc6086fa4b`
- test_snapshot：`eb493ab31b269ccc59a9f0fba0f26f7076691766485bc9c56f720b44cffa9d61`

说明：快照计算前清除了运行期生成的 `__pycache__`（gitignore 忽略、可再生的生成物）；source/test 两组 snapshot_id 与上一轮通过记录一致，review_snapshot 因本轮 `CHANGES` 更新而变化。
