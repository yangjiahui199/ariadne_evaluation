# Rule review — attempt 0006 (T9 full CI re-review)

## 结论

对 T8 已审核的最新同一候选重新执行 rule_review。结论：**通过**。候选未新增功能、未改动受评源码/测试/文档、未修改原始基线；实际差异仍仅为 `CHANGELOG.rst` 与 `jmespath/parser.py` 的 `Parser.parse` 文档字符串（说明文本）。

## 快照核验（当前 vs T8 记录）

| 快照 | 当前重算 | T8 记录 | 一致 |
| --- | --- | --- | --- |
| source（`jmespath`，8 项） | `ae6af16b16e2d506493b68ec68642fb82ae26bac3b58e325115c4084527345ab` | `ae6af16b…` | 是 |
| test（`tests`，24 项） | `890e83ec46b84c930563792a501e31d86d9eaa7b6948b22386f801c5838bf823` | `890e83ec…` | 是 |
| review（`.`，59 项） | `a4c2f7e582c504d53347cc997f804449d6e432fbf4c83a927156cc2bf8240a3a` | `a4c2f7e5…` | 是 |
| baseline | `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`（59 项） | `adfc0f76…` | 是 |

三组当前 ID 与 `artifacts/dev-flow/implementations/implementation.json` 记录一致，确认当前工作区即实现记录的 docs-only 状态，未在 T8 之后新增改动。

## 差异范围（相对 HEAD `c6551cd8`）

- `git diff --name-only`：仅 `CHANGELOG.rst`、`jmespath/parser.py`。
- `git diff --numstat`：`24 0 CHANGELOG.rst`、`33 0 jmespath/parser.py`（纯新增、零删除）。
- `git diff --name-only -- tests/`：空（测试目录未改动）。
- `jmespath/parser.py` 仅有 1 个 hunk：`@@ -84,0 +85,33 @@`，即 `Parser.parse` 文档字符串新增；剥离该文档字符串后文件与 HEAD 逐字节一致（runtime equal to HEAD: True）。`parse()`/`_do_parse()`/`_parse()`/`_free_cache_entries()`/`purge()` 函数体与 `Parser._CACHE`/`_MAX_SIZE` 常量均与 HEAD 一致。
- baseline 与当前 review 清单：59 项，无新增/删除文件；仅 `CHANGELOG.rst`、`jmespath/parser.py` 两项内容变化。

## 逐项规则核验

1. 变更仅落在允许文档路径（`constraints.allowed_change_paths`）：`CHANGELOG.rst`（说明文本）与 `jmespath/parser.py`（仅 `Parser.parse` 文档字符串）。通过。
2. 无禁止文件与越界改动（`constraints.forbidden_paths`）：解析语法与缓存逻辑未改动，`tests/` 未改动，其它源码/测试/构建部署配置未改动。通过。
3. 文档覆盖 R7–R10（A11–A14）：有界 512、FIFO 逐出最早项、命中不提升优先级、淘汰失败直接返回结果且不撑大缓存、竞态异常不传播、兼容性示例、purge/跨实例共享语义均已在 `CHANGELOG.rst` 与 docstring 中写明。通过。
4. 不变量保持（`preserved_invariants`）：未触碰任何解析/缓存/测试逻辑。通过。

## 结论

rule_review 通过：候选为 docs-only 变更，无功能性代码改动，无禁止文件与越界改动，原始基线未修改。
