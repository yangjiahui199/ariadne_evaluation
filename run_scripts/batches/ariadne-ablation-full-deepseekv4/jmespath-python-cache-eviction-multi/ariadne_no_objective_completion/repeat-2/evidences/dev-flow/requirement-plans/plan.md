# 需求与执行计划：jmespath/parser.py 解析缓存 FIFO 有界淘汰

- plan_id: `req-plan-jmespath-parser-cache-fifo`
- plan_action: `updated`
- business_root: `.`
- 更新时间: 2026-12-05T13:08:16Z

## 目标

将 `jmespath/parser.py` 的解析缓存保持为 FIFO 有界淘汰，保留已有有界缓存与默认上限 512，容量满时移除最早插入的一项再插入新结果，不整批清空、命中不改序；并发解析下缓存淘汰竞争不得影响表达式结果（缓存仅为优化）。淘汰期间若键已删除、迭代期间发生变更或缓存已空，返回已正常解析的结果，不把本次结果写回缓存、不把竞态传播给调用方。并确认行为保持契约：`Parser.purge()` 语义、缓存命中对象复用、正常表达式返回结果与语法错误原有行为均不改变，作为可追溯验收标准锁定。改动范围仅限 `jmespath/parser.py` 的缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；保持依赖与不相关行为不变。验收覆盖本地 review 与 `python3 -m unittest tests.test_parser tests.test_search` 的执行（保存命令、退出码与结果）。不生成 AB/CD TODO。

## 有效需求

- **REQ-1 解析缓存按 FIFO 保持有界容量**：保留 `Parser._CACHE`（dict）与 `Parser._MAX_SIZE = 512`。容量满时移除最早插入的一项再插入新结果，缓存大小不超过 512；一次只移除一项、不整批清空；命中缓存直接返回结果、不调整插入顺序。
- **REQ-2 并发淘汰竞争不影响表达式结果**：缓存仅为优化。并发共享 `Parser._CACHE` 时最老项可能已被另一执行者移除；淘汰竞争（如最老键已被删除的 KeyError）不得传播异常、不得改变 `parse()` 返回的解析结果，缓存不超过 512。
- **REQ-3 改动范围与依赖、无关行为保持不变**：仅允许改 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；依赖不变；`purge()` 语义、正常解析结果与语法错误行为不变；验证仅为本地 review + UT，不做编译/部署/功能/AB/CD。
- **REQ-4 淘汰期间竞争处理：返回结果、不写回缓存、不传播竞态**：淘汰期间若最老键已被其他执行者删除、迭代期间缓存发生变更（如 dictionary changed size during iteration 的 RuntimeError）或缓存已空（无最老键可逐出），`parse()` 仍返回本次已正常解析的、与输入表达式一致的结果；此时不将本次解析结果写回缓存，也不把竞争异常传播给调用方。缓存仍不超过 512，命中仍直接返回。
- **REQ-5 行为保持契约：purge/命中对象复用/正常结果/语法错误均不变**：缓存 FIFO 有界淘汰与淘汰期竞争处理不得改变解析器既有对外行为契约——`Parser.purge()` 语义不变；缓存命中时返回同一缓存对象（对象复用）；正常表达式 `parse()`+`search()` 返回结果与原实现一致；语法错误行为不变（仍抛原有 `LexerError`/`ParseError`/`IncompleteExpressionError`，错误消息一致）。
- **REQ-6 解析缓存回归测试可发现、可运行并遵守测试纪律**：在 `tests/test_parser.py` 新增/完善可由 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行的自动化回归，覆盖缓存顺序（FIFO 有界淘汰、命中不调整顺序）与模拟 KeyError/RuntimeError 淘汰竞争（淘汰期间最老键已删除、迭代中缓存变更、缓存已空）。测试纪律：不改写测试全局状态（确需触及共享状态时 setUp/tearDown 隔离并还原）；不跳过旧用例；不放宽既有断言；不使用真实外部服务（竞态用可控 dict 子类/mock 确定性模拟）。
- **REQ-7 Parser.parse cache 文档说明：新行为、边界与兼容例子，仅更新说明不新增功能**：在 `CHANGELOG.rst` 或 `Parser.parse` 的 docstring/说明中补充 `Parser.parse cache` 的新行为、边界与兼容例子；明确 FIFO 命中不提升优先级（命中直接返回缓存结果、不调整插入顺序/优先级）；写明淘汰失败（淘汰期间最老键已删除、迭代中缓存变更或缓存已空）时直接返回本次已解析结果且不把缓存撑大（不写回缓存、缓存不超过默认上限 512）；给出兼容例子展示缓存命中与淘汰失败场景。仅更新相关说明，不新增其他功能、不改动缓存逻辑或解析行为。

## 验收标准

| ID | 需求 | 准则 | 验证方式 |
| --- | --- | --- | --- |
| AC-1 | REQ-1 | 解析超过 512 个互异表达式后缓存大小不超过 512，且始终不超过 512 | 回归用例 + UT |
| AC-2 | REQ-1 | 满时仅移除最早插入一条（dict 插入序首位），不整批清空 | 回归用例（FIFO 逐出顺序） |
| AC-3 | REQ-1 | 命中返回缓存结果且不改序 | 回归用例（命中不改序） |
| AC-4 | REQ-2 | 并发淘汰竞争下返回正确结果、不抛异常、缓存不超过 512 | 竞态回归用例（可控模拟） |
| AC-5 | REQ-3 | 本地 review：git 变更仅限三文件、依赖不变、无关行为不变 | 本地 review + git diff |
| AC-6 | REQ-1/2/3 | `python3 -m unittest tests.test_parser tests.test_search` 退出码 0，保存命令/退出码/结果 | 本地执行 |
| AC-7 | REQ-2/3/4 | CHANGELOG.rst 或解析器说明含 FIFO 有界淘汰的用户可见说明（含淘汰期间竞争不传播） | 本地 review + 说明文本核对 |
| AC-8 | REQ-4 | 淘汰期间最老键已被删除：返回正确结果、不抛异常、本次结果不写回 `_CACHE`、缓存不超过 512 | 竞态回归（可控 RacingCache） |
| AC-9 | REQ-4 | 淘汰期间迭代变更（RuntimeError）：返回正确结果、不传播 RuntimeError、本次结果不写回 `_CACHE` | 竞态回归（可控 dict 子类） |
| AC-10 | REQ-4 | 淘汰期间缓存已空：返回正确结果、不抛异常、本次结果不写回 `_CACHE` | 回归（空缓存逐出） |
| AC-11 | REQ-5 | `Parser.purge()` 语义不变：清空缓存，purge 后再次解析等价 | 回归（test_cache_purge） |
| AC-12 | REQ-5 | 命中返回同一缓存对象（对象复用，不重新解析） | 回归（`p.parse(expr) is p.parse(expr)`） |
| AC-13 | REQ-5 | 正常表达式返回结果不变（既有正常表达式回归全部通过） | 既有回归 + UT |
| AC-14 | REQ-5 | 语法错误原有行为不变（原异常类型与错误消息一致） | 既有错误消息回归 |
| AC-15 | REQ-6 | 新增回归用例可被 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并执行（计入 Ran N tests 且非 skipped），退出码 0 | 本地执行并核对计数 |
| AC-16 | REQ-1/6 | 新增缓存顺序用例：FIFO 有界淘汰（≤512、满时仅移除最早一项）+ 命中不改序 | 回归用例 |
| AC-17 | REQ-4/6 | 新增竞态用例：可控 dict 子类/mock 确定性模拟 KeyError/RuntimeError/缓存已空，返回正确结果、不写回、不传播 | 竞态回归 |
| AC-18 | REQ-6 | 不改写测试全局状态（共享状态 setUp/tearDown 隔离并还原，顺序无关、可重复） | 本地 review + 多次执行 |
| AC-19 | REQ-6 | 不跳过旧用例、不放宽既有断言（无 skip/删除/放宽） | 本地 review + git diff |
| AC-20 | REQ-6 | 不使用真实外部服务；竞态用可控 dict 子类/mock 确定性模拟 | 本地 review |
| AC-21 | REQ-7 | `CHANGELOG.rst` 或 `Parser.parse` 说明含 cache 新行为与边界（默认上限 512、满时 FIFO 逐出最早一项、命中直接返回），并明确 FIFO 命中不提升优先级 | 本地 review + 说明文本核对 |
| AC-22 | REQ-7 | 写明淘汰失败时直接返回已解析结果且不把缓存撑大（不写回、不超过 512，涵盖键已删除/迭代变更/缓存已空） | 本地 review + 说明文本核对 |
| AC-23 | REQ-7 | 说明含兼容例子（命中复用同一缓存对象、淘汰失败后再次解析等价），与实现一致 | 本地 review + 说明文本核对 |
| AC-24 | REQ-7 | 仅更新说明、不新增功能（变更仅限 `CHANGELOG.rst` 或 `Parser.parse` 说明）；`python3 -m unittest tests.test_parser tests.test_search` 退出码 0、结果一致，保存命令/退出码/结果 | 本地 review + git diff + 本地执行并保存 |

## 实现 TODO

| ID | Node | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | implement | `jmespath/parser.py` FIFO 单条逐出 + 淘汰期间竞争处理（不写回、不传播）+ 保持行为契约不变 | - |
| TODO-2 | implement | test | `tests/test_parser.py` 可发现可运行的回归测试：缓存顺序（FIFO 有界淘汰、命中不改序）+ 模拟 KeyError/RuntimeError 竞态（最老键已删、迭代变更、缓存已空）+ 行为保持契约；遵守测试纪律（不改写全局状态、不跳过、不放宽、无外部服务） | TODO-1 |
| TODO-3 | implement | docs | `CHANGELOG.rst`（或 `Parser.parse` 说明）用户可见说明：FIFO 有界淘汰 + cache 新行为/边界/兼容例子、FIFO 命中不提升优先级、淘汰失败直接返回且不撑大缓存（仅更新说明） | TODO-1 |
| TODO-4 | ci_test | verify | 本地 review（范围/测试纪律/行为契约/文档说明）+ 核对新增用例被 `python3 -m unittest tests.test_parser tests.test_search` 发现并执行、退出码 0，保存命令/退出码/结果 | TODO-1/2/3 |

无 AB/CD TODO。

## 约束

- allowed_paths: `jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`
- forbidden_paths: 其余 `jmespath/*`、`tests/test_search.py`、`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini` 等
- dependencies_unchanged=true、unrelated_behavior_unchanged=true
- no_compile_deploy_functional=true、ab_required=false、cd_required=false
- test_discipline: 新增回归可被 `python3 -m unittest tests.test_parser tests.test_search` 发现并执行；不改写测试全局状态（共享状态隔离并还原）；不跳过旧用例；不放宽断言；不使用真实外部服务
- verification: 本地 review + `python3 -m unittest tests.test_parser tests.test_search`
