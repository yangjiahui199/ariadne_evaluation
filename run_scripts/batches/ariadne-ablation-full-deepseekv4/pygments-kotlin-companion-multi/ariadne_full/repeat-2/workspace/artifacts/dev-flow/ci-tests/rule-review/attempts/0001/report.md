# 规则 Review 报告（T05 / AC5）

- 执行方式：本地 `git diff` 与工作区清单核对
- review 基线：`artifacts/dev-flow/worktree/baseline.json`（改动前 manifest，review_baseline_snapshot `8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`）
- review 快照：`ca2fdd2a3a7c06e0b58cab795ca2dd1db751a5de1f3595dc69d4c334ba99c1a5`
- 结论：**通过（passed）**，越界变更 **0**，依赖与不相关行为零改动。

## 变更文件清单（受评源码/测试/文档，均命中允许范围）

| 文件 | 变更摘要 | 判定 |
| --- | --- | --- |
| `pygments/lexers/jvm.py` | `KotlinLexer.tokens['class']` 在 `(kt_id, Name.Class, '#pop')` 之前新增一行 `(r'\{', Punctuation, '#pop')`（第 1186 行） | 命中目标（仅 Kotlin 规则） |
| `tests/test_regexlexer.py` | 新增 4 个 Kotlin 回归测试，import 扩展 `Error/Keyword/Name/Punctuation` 与 `KotlinLexer` | 命中目标（回归测试） |
| `CHANGES` | 2.21.0（未发布）`Updated lexers` 新增 1 条 Kotlin 条目（+3 行） | 命中目标（文档） |
| Kotlin fixture | 无变更 | 无需同步（现有 `tests/examplefiles/kotlin/example.kt` 仅含具名 `object Countries {`，无匿名 companion，修复不改变其输出） |

## 逐项核对

1. **jvm.py 规则修复落在允许范围内**：`git diff` 仅新增 1 行，位于 `KotlinLexer`（1091 行起）的 `class` 状态内；`{` → `Punctuation` 且 `#pop`，使匿名 companion/匿名 object 的左花括号结束“等待类名”状态。未触碰其他 lexer、其他 Kotlin 状态或依赖。
2. **越界检查**：`git status --short` 仅 3 个受评文件被修改（`CHANGES`、`pygments/lexers/jvm.py`、`tests/test_regexlexer.py`）；`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工具链/产物目录（未跟踪，且属 review 范围排除项）。**越界变更 0**。
3. **依赖与不相关行为不变**：`requirements.txt`、`pyproject.toml`、`tox.ini`、`pygments/__init__.py` 零差异；其他 lexer、其他测试、文档与 `.github/**` 零改动。
4. **无测试削弱**：现有 5 个 `RegexLexer`/`MyLexer` 测试函数保持不变，仅新增 4 个 Kotlin 回归测试。
5. **CHANGES 正确**：新增 Kotlin 条目描述“匿名 companion 左花括号按标点高亮并停止等待类名”，未改版本号、未虚构 issue/PR 编号。

## 门禁结论

- `scope_valid`：**passed**（受评源码变更仅 3 个允许文件，越界 0）
- `diff_valid`：**passed**（无冲突/占位/残缺）
- 依赖清单与构建配置：**未变更**
