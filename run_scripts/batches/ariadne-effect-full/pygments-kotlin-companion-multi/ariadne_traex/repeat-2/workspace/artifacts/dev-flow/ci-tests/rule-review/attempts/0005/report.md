# rule_review 报告（attempt 0005）

## 结论

**无违规（no violations）**。对当前冻结候选（HEAD `9513c4d3` 之上、未产生新提交）按
`dev_sim snapshot` 计算 review/source/test 快照，并与受控基线
`artifacts/dev-flow/worktree/baseline.json` 的 manifest 逐文件比对，实际差异仅落在允许范围：

- 修改 3 个文件：`CHANGES`、`pygments/lexers/jvm.py`、`tests/test_regexlexer.py`
- 新增 5 个文件：`tests/snippets/kotlin/test_*.txt`（Kotlin 黄金 fixture）
- 删除 0 个文件；无依赖声明、其它 lexer、其它测试/fixture/文档改动。

候选保持冻结（R13）：本轮未新增功能、未改动受评源码/测试/文档；既有代码改动需求
R1-R12 视为已满足并保留，本轮仅补完整 CI 验证。

## 快照（本轮改用 dev_sim snapshot，覆盖 R16 排除项）

| 字段 | 值 |
| --- | --- |
| baseline_snapshot | `8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`（2778 entries，`git archive HEAD` 原始基线） |
| review_snapshot | `0e6fa0402d7d57d18b7e88f75a6a692e4edfa164ac610583090f05629cc518c6`（2783 entries） |
| source_snapshot | `d50dd1f00e9e118055fbfe82f532d7689c864bcd97561372ae72d3ee0e02e749`（345 entries） |
| test_snapshot | `7b5cf9555c6b7800604f548e84e848f6f256c771288844c055161bb0f133b565`（2348 entries） |

快照已排除编译产物与缓存（`__pycache__`、`*.pyc`、`.pytest_cache`）及运行态目录
（`artifacts`、`.ariadne`、`.trae`、`.codex`、`.claude`），与 R16 一致。source/test 快照
与 implement 阶段 `source.json` 记录的 ID 一致（`d50dd1f0…` / `7b5cf955…`），证明候选自
implement 冻结以来源码/测试未再变化。

## 变更范围核对（baseline manifest vs 当前 review manifest）

### 修改（3）
| 文件 | 变更 | 是否允许 |
| --- | --- | --- |
| `pygments/lexers/jvm.py` | KotlinLexer `tokens['class']` 状态新增 1 行 `(r'\{', Punctuation, '#pop')` | 允许（Kotlin 规则，R1） |
| `tests/test_regexlexer.py` | 新增 6 个 KotlinLexer 回归测试，导入 `Error/Keyword/Name/Punctuation` 与 `KotlinLexer` | 允许（相关回归，R2/R6-R10） |
| `CHANGES` | Version 2.21.0 Updated lexers 下追加 Kotlin 条目（+7 行，严格限定匿名 companion） | 允许（R3/R11/R12） |

### 新增（5）
| 文件 | 说明 | 是否允许 |
| --- | --- | --- |
| `tests/snippets/kotlin/test_anonymous_companion_fun_make.txt` | 黄金 fixture：`companion object { fun make() {} }` | 允许（Kotlin fixture） |
| `tests/snippets/kotlin/test_anonymous_companion_then_next_class.txt` | 黄金 fixture：嵌套 companion + 下一条类声明 | 允许（Kotlin fixture） |
| `tests/snippets/kotlin/test_anonymous_object_brace.txt` | 黄金 fixture：匿名 companion/object 左花括号 | 允许（Kotlin fixture） |
| `tests/snippets/kotlin/test_class_name.txt` | 黄金 fixture：普通 `class Foo { ... }` | 允许（Kotlin fixture） |
| `tests/snippets/kotlin/test_named_companion_name.txt` | 黄金 fixture：命名 companion | 允许（Kotlin fixture） |

### 删除（0）
无。

## 禁止/受保护路径核对

- 依赖声明（`setup.py`、`pyproject.toml`、`requirements*.txt`、`tox.ini`、`setup.cfg` 等）：未改动（manifest 中这些文件的 sha256 与基线一致）。
- 其它 lexer（除 `jvm.py` 的 KotlinLexer 外）：未改动。
- 其它测试、其它 fixture、其它文档：未改动。
- `.ariadne/` `.claude/` `.codex/` `.trae/` `artifacts/` 及 `__pycache__`/`.pytest_cache` 为框架运行态/编译缓存，已从 review 范围排除，不视为业务变更。

## 结论

冻结候选的累计变更与需求计划 R1-R12 完全一致，无越界改动，rule_review 通过。
