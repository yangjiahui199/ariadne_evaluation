# requirement_plan 更新记录：新增 Parser.parse 缓存自动化回归（两类用例 + 隔离/保守约束）

- 时间：2026-12-05T12:58:48Z
- 结论：修改既有计划（plan_action=updated），五项门禁全部通过。

## 1. 前置核验

- 读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 dev-sim skill installed=true。
- 前置满足，无需返回 prepare_required。

## 2. 现状分析

- 已有计划 `plan.json`（plan_id=jmespath-python-cache-eviction-multi）为 FIFO 有界缓存 + 淘汰竞态 + 保留契约计划，含 REQ-1..9、AC-1.1..9.6、TODO-1..9。
- `jmespath/parser.py` 已由基线实现 FIFO 单条目淘汰与竞态防护（`_free_cache_entries()` 用 `next(iter(_CACHE))` + `pop(oldest_key, None)`，规避 StopIteration/KeyError/RuntimeError；`_cache_expression()` 竞态时跳过写回；命中直接 return cached；`purge()` 清空）。
- `tests/test_parser.py` 已含 FIFO 顺序、命中不改序、三种竞态与保留契约回归；既有竞态测试部分使用 `mock.patch('builtins.iter', ...)`。
- 本轮 task 聚焦为 `Parser.parse` 缓存新增两类可被 `python3 -m unittest tests.test_parser tests.test_search` 发现并运行的自动化回归，并新增隔离/保守约束（局部 mock 恢复/清理、不跳过、不放宽、无外部服务）与测试优先范围（主要为 tests/test_parser.py，必要时仅 CHANGELOG.rst/解析器说明）。属“修改”，非复用或首次创建。

## 3. 需求调整

- 新增 REQ-10「新增可发现的缓存顺序行为回归」：FIFO 淘汰顺序、容量满仅淘汰最早插入项、命中不调整顺序；断言基于 `_CACHE` 插入序，不使用真实外部服务。验收 AC-10.1~10.5。
- 新增 REQ-11「新增局部 mock 淘汰竞态回归」：局部 mock 模拟键已删除（KeyError 路径）、迭代期间缓存变更（RuntimeError）、缓存已空（StopIteration），断言返回正常结果、不写回、不传播。验收 AC-11.1~11.5。
- 新增 REQ-12「回归隔离与保守约束（本轮测试优先）」：局部 mock + 测试内恢复/清理、不污染全局状态、不跳过旧用例、不放宽既有断言、不使用真实外部服务；本轮范围主要为 tests/test_parser.py，必要时仅 CHANGELOG.rst/解析器说明，jmespath/parser.py 只读核实。验收 AC-12.1~12.5。
- 约束调整：allowed_paths 收紧为 `["tests/test_parser.py", "CHANGELOG.rst"]`，新增 verify_only_paths=["jmespath/parser.py"] 与 test_state_isolation / skip_existing_cases=false / relax_existing_assertions=false / external_services=not_used。
- TODO 调整：TODO-1/TODO-6 更新为“只读核实，不改写”；TODO-2/TODO-7 细化两类回归的完成条件并追加 REQ-10/11/12 与对应 AC；TODO-4/TODO-5 追加 REQ-10/11/12 与 AC-10.x/11.x/12.x 的验收映射。

## 4. 门禁自检

- requirements_complete=passed：12 项有效需求完整覆盖本轮请求。
- acceptance_traceable=passed：REQ-10→AC-10.1~10.5、REQ-11→AC-11.1~11.5、REQ-12→AC-12.1~12.5，均可对应代码/命令/文档证据。
- todos_traceable=passed：新增需求由 TODO-2/TODO-7/TODO-4/TODO-5 承接，无孤儿 TODO、无 AB/CD TODO。
- dependencies_valid=passed：依赖图无环且有序，实现→测试/文档→review→单测可执行。
- policy_preserved=passed：未生成 AB/CD TODO；范围收紧为测试优先且 parser.py 只读；排除模拟编译/部署/功能测试/AB/CD；无需人工确认；既有 REQ/AC/TODO 保留且 ID 稳定；隔离约束为固化而非放宽。
