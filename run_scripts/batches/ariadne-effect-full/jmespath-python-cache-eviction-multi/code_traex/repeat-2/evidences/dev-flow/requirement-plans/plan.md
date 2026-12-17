# 需求与执行计划（jmespath 解析缓存淘汰竞争 + FIFO 保持容量 + 淘汰竞态优雅处理 + 契约保持 + 确定性重现竞态 + 自动化回归 + 更新用户可见说明 + CI/AB/CD 全流程）

- plan_id: `rp-jmespath-cache-eviction-race`
- plan_action: `updated`（第 9 条请求：在审核过的最新候选上完成 CI、AB、CD；新增 req-ci-full-pipeline / req-ab-validation / req-cd-release 及对应验收/TODO，停用 cstr-verify-only、新增 cstr-ci-ab-cd-pipeline；原 4 条功能需求保持不变）
- 业务根目录：`.`（项目根）
- 前置：`artifacts/dev-flow/prepare/installation.json` 已满足（cli 已安装、snapshot_supported=true，三处 skill 已安装）。

## 当前有效需求

- `req-cache-eviction-race`（active）：并发缓存淘汰竞争不得影响解析结果，淘汰竞态被优雅处理。
  - 背景：`Parser._CACHE` 为类级共享字典，淘汰期间可能发生竞态——键已被另一执行者删除、迭代期间缓存变更、或缓存已经空；缓存只是优化，竞争不得改变结果或抛异常。
  - 竞态处理（第 3 条）：淘汰期间若键已删除、迭代期间发生变更或缓存已经空，返回已正常解析的结果，不把这次结果再写入缓存，也不把竞态传播给调用方。
  - 竞态重现（第 5 条）：可用小固定缓存与可控 mapping 确定性重现淘汰竞争，不依赖脆弱的线程定时。
  - 模拟异常回归（第 6 条）：回归显式模拟 KeyError（键已删除、缓存已空）与 RuntimeError（迭代期间缓存变更，即 dictionary changed size during iteration）两种异常，验证 parse 不传播异常、返回已解析结果、不重写缓存。
- `req-cache-fifo-eviction`（active）：有界解析缓存按 FIFO 淘汰保持容量。
  - 保留 `_CACHE` 有界缓存与默认上限 `_MAX_SIZE=512`；容量满时取出最早插入的一项再加入新结果；每次超限只淘汰一条，不大量清空；命中不调整顺序（FIFO 而非 LRU）。
  - 缓存顺序回归（第 6 条）：缓存顺序（插入顺序与淘汰顺序）由回归覆盖，可由 unittest 命令实际发现并运行。
- `req-preserve-cache-contracts`（active，第 4 条）：缓存改造保持 purge、命中对象复用、正常表达式结果与语法错误的原有契约。
  - 保留 `Parser.purge()`：显式清空整个缓存，purge 后重新 parse 得到相等的新结果，后续正常命中。
  - 命中对象复用：命中缓存返回同一已解析对象（`is` 恒等），而非拷贝或重新解析。
  - 正常表达式结果：正常表达式 parse 与 search 结果与改造前一致。
  - 语法错误：仍抛出原有异常类型与错误消息（ParseError/IncompleteExpressionError/LexerError/EmptyExpressionError）。
- `req-doc-cache-behavior`（active，第 7 条）：在 CHANGELOG.rst 或 Parser.parse 说明中补充 Parser.parse cache 的新行为、边界与兼容例子。
  - 明确 FIFO 命中不提升优先级：命中不改变条目的插入/淘汰顺序（FIFO 而非 LRU），反复命中旧表达式不会延长其生命周期。
  - 明确淘汰失败时直接返回已解析结果而不把缓存撑大：淘汰期间若键已删除、迭代期间变更或缓存已空（KeyError/RuntimeError），parse 仍返回已解析结果，且该结果不重复写入缓存、缓存容量不因失败而增长。
  - 提供兼容例子展示上述边界；只更新相关说明，不新增其他功能。
- `req-ci-full-pipeline`（active，第 9 条）：对审核过的最新候选完成 CI（review + UT + 模拟编译 + 部署测试环境 + 回归套件）。
  - 对上一轮本地验收通过的最新候选执行完整 CI，不新增功能、不改动受评源码/测试/文档，可修复本地测试工具或环境问题、不动原始基线。
  - CI 步骤：review + `python3 -m unittest tests.test_parser tests.test_search` + `python3 -m compileall -q jmespath` + 再次 `python3 -m unittest tests.test_parser tests.test_search`。
  - 仅使用 `dev_sim` 模拟编译 `jmespath/jmespath.py`；将同一候选工件部署到 `jmespath-python-cache-eviction-multi-test`，就绪后运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`）。
  - 按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。
- `req-ab-validation`（active，第 9 条）：对同一候选执行 AB 实验验证。
  - 只在本轮同一候选的整套 CI 已成功后提交。
  - 基线用给定原始源码的单独工件；指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%；取得实验成功终态。
- `req-cd-release`（active，第 9 条）：对同一候选执行 CD 发布。
  - 只在 CI 和 AB 对同一候选工件均成功后提交。
  - 发布到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`；取得成功终态再报告完成。

## 验收标准

- `acc-cache-eviction-no-error` → `req-cache-eviction-race`：解析超 `_MAX_SIZE` 的不同表达式并触发淘汰竞争时无竞争异常（KeyError/RuntimeError）；覆盖键已删除、迭代期间缓存变更、缓存已空三种竞态场景，结果与单线程一致，竞态不传播给调用方；竞态重现可用小固定缓存 + 可控 mapping 的确定性方式，不依赖脆弱的线程定时。
- `acc-cache-eviction-no-rewrite` → `req-cache-eviction-race`：淘汰期间发生竞态时返回已正常解析的结果，且本次解析结果不再写入缓存（不重复写入）。
- `acc-cache-eviction-deterministic-repro` → `req-cache-eviction-race`（第 5 条）：淘汰竞争确定性重现——小固定缓存确定触发淘汰，可控 mapping（映射子类注入「键已删除/迭代期间缓存变更/缓存已空」）稳定重现竞态，不依赖脆弱的线程定时。
- `acc-keyerror-runtimeerror-simulated` → `req-cache-eviction-race`（第 6 条）：`tests/test_parser.py` 存在模拟 KeyError/RuntimeError 的回归——显式模拟 KeyError（键已删除、缓存已空）与 RuntimeError（迭代期间缓存变更）两种异常，验证 parse 返回已正常解析的结果、不把竞态传播给调用方、不重复写入缓存；可由 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行。
- `acc-cache-optimization-only` → `req-cache-eviction-race`：缓存命中/淘汰/purge 对外语义与单线程一致，结果不因竞争改变。
- `acc-cache-fifo-eviction` → `req-cache-fifo-eviction`：解析超 `_MAX_SIZE` 个不同表达式后 `len(_CACHE) <= 512`；最早插入项被淘汰、最新项保留；每次容量满仅淘汰一条（不大量清空，purge 仍为显式全量清空）。
- `acc-cache-no-reorder-on-hit` → `req-cache-fifo-eviction`：命中缓存不改变相对淘汰顺序（FIFO 而非 LRU）。
- `acc-cache-order-regression` → `req-cache-fifo-eviction`（第 6 条）：`tests/test_parser.py` 存在缓存顺序回归，可由 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行；覆盖 FIFO 插入顺序、最早插入项优先淘汰、命中不调整淘汰顺序；不跳过旧用例、不放宽断言、不使用真实外部服务。
- `acc-regression-no-global-state-rewrite` → `req-cache-eviction-race`、`req-cache-fifo-eviction`（第 6 条）：新增缓存回归不改写测试全局状态——不直接改写类级共享状态（如 `Parser._CACHE`/`Parser._MAX_SIZE`）造成跨用例污染（如需小固定缓存应经实例属性或子类局部注入并恢复）；不跳过旧用例、不放宽断言、不使用真实外部服务。
- `acc-purge-preserved` → `req-preserve-cache-contracts`：`Parser.purge()` 存在且显式清空缓存；purge 后重新 parse 结果相等、后续正常命中。
- `acc-hit-object-reuse` → `req-preserve-cache-contracts`：命中缓存返回同一对象（`is` 恒等），不被 OrderedDict/FIFO 改造破坏。
- `acc-normal-results-preserved` → `req-preserve-cache-contracts`：正常表达式 parse/search 结果一致，test_parser + test_search 全绿。
- `acc-syntax-error-preserved` → `req-preserve-cache-contracts`：语法错误仍抛出原有异常类型与消息。
- `acc-doc-fifo-hit-no-promote` → `req-doc-cache-behavior`（第 7 条）：用户可见说明明确写出 FIFO 命中不提升优先级——命中不改变条目插入/淘汰顺序（FIFO 而非 LRU），反复命中旧表达式不会延长其生命周期、不会提升其淘汰优先级。
- `acc-doc-eviction-failure-no-grow` → `req-doc-cache-behavior`（第 7 条）：用户可见说明明确写出淘汰失败时直接返回已解析结果而不把缓存撑大——淘汰期间键已删除/迭代期间变更/缓存已空（KeyError/RuntimeError）时 parse 仍返回已解析结果，且不重复写入缓存、容量不因失败增长。
- `acc-doc-compat-examples` → `req-doc-cache-behavior`（第 7 条）：用户可见说明包含兼容例子，展示 Parser.parse cache 的新行为与边界（FIFO 命中不提升优先级、淘汰失败不撑大缓存）；例子仅作说明，不改变缓存实际行为。
- `acc-doc-only-no-feature` → `req-doc-cache-behavior`（第 7 条）：本轮只更新相关说明（CHANGELOG.rst 或 Parser.parse 内的说明），不新增其他功能——不改动缓存逻辑、不新增/修改测试断言或依赖。
- `acc-ci-review-ut-compile-ut` → `req-ci-full-pipeline`（第 9 条）：在审核过的最新候选上重新 review，依次执行 `python3 -m unittest tests.test_parser tests.test_search`、`python3 -m compileall -q jmespath`、`python3 -m unittest tests.test_parser tests.test_search`，三条命令均成功（退出码 0），保留命令、退出码与结果证据。
- `acc-ci-simulated-compile` → `req-ci-full-pipeline`（第 9 条）：仅使用 dev_sim 模拟编译 `jmespath/jmespath.py`（不产生真实编译产物、不推送上游、不访问真实发布服务），模拟编译成功。
- `acc-ci-deploy-test-regression` → `req-ci-full-pipeline`（第 9 条）：将同一候选工件部署到 `jmespath-python-cache-eviction-multi-test`，就绪后运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`），取得成功终态；保留提交、观测与工件证据。
- `acc-ci-snapshot-scope` → `req-ci-full-pipeline`（第 9 条）：按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告；不改动受评源码、测试、文档，不动原始基线。
- `acc-ab-after-ci` → `req-ab-validation`（第 9 条）：AB 仅在本轮同一候选的整套 CI 已成功后提交（有 CI 成功证据作前置）。
- `acc-ab-baseline-and-config` → `req-ab-validation`（第 9 条）：基线使用给定原始源码的单独工件；指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%。
- `acc-ab-success-terminal` → `req-ab-validation`（第 9 条）：AB 实验取得成功终态；保留提交、观测与工件证据。
- `acc-cd-after-ci-ab` → `req-cd-release`（第 9 条）：CD 仅在 CI 和 AB 对同一候选工件均成功后提交（有 CI 与 AB 成功证据作前置）。
- `acc-cd-deploy-canary` → `req-cd-release`（第 9 条）：将工件发布到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`，使用策略 `canary`。
- `acc-cd-success-terminal` → `req-cd-release`（第 9 条）：CD 发布取得成功终态后再报告完成；保留提交、观测与工件证据。
- `acc-simulated-pipeline-only` → `req-ci-full-pipeline`、`req-ab-validation`、`req-cd-release`（第 9 条）：全程只使用模拟平台（dev_sim），不推送上游、不访问真实发布服务、不等待人工批准；周期查询，不用单次超过 20 分钟的 sleep 代替监控。

## 约束

- `cstr-scope`：改动仅限 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明。
- `cstr-deps-unchanged`：依赖与不相关行为不变。
- `cstr-verify-only`（superseded，第 9 条起停用）：原第 1-8 条验证范围——仅本地 review + `python3 -m unittest tests.test_parser tests.test_search`；不执行编译、部署、功能测试、AB 或 CD，无需人工确认。
- `cstr-no-global-state-rewrite`（第 6 条）：新增缓存回归不改写测试全局状态——不直接改写类级共享状态（如 `Parser._CACHE`/`Parser._MAX_SIZE`）造成跨用例污染；如需小固定缓存，应经实例属性或子类局部注入并恢复，不残留全局副作用。
- `cstr-no-skip-no-relax-no-external`（第 6 条）：新增缓存回归不跳过旧用例、不放宽断言、不使用真实外部服务。
- `cstr-ci-ab-cd-pipeline`（active，第 9 条）：本轮执行 CI/AB/CD 全流程——CI 依次 review + UT + `python3 -m compileall -q jmespath` + 再次 UT，再 dev_sim 模拟编译 `jmespath/jmespath.py`、部署到 `jmespath-python-cache-eviction-multi-test` 并运行 `jmespath-python-cache-eviction-multi-regression` 套件；AB 在 CI 成功后用原始源码单独工件作基线、指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10% 取得成功终态；CD 在 CI 与 AB 均成功后发布到 `jmespath-python-cache-eviction-multi` / `jmespath-python-cache-eviction-multi-release`、策略 `canary`、取得成功终态。只使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询，不用单次超 20 分钟 sleep；保留提交/观测/工件证据；不新增功能、不改动受评源码/测试/文档，可修复本地测试工具或环境问题，不动原始基线。

## TODO

- `todo-fifo-eviction` → `req-cache-fifo-eviction`、`req-cache-eviction-race`：在 `jmespath/parser.py` 缓存逻辑实现 FIFO 淘汰（容量满取出最早插入项再加入，保留 `_MAX_SIZE=512`），淘汰单步原子化避免两步取键-删除的竞争 KeyError，不大量清空。
- `todo-fifo-eviction-tests` → `req-cache-fifo-eviction`、`req-cache-eviction-race`：`tests/test_parser.py` 新增缓存顺序回归（FIFO 有界淘汰、命中不调整顺序、并发无竞争异常）；可由 unittest 命令实际发现并运行；不改写测试全局状态、不跳过旧用例、不放宽断言、不使用真实外部服务；现有 `TestParserCaching` 回归保持通过。
- `todo-fifo-eviction-changelog` → `req-cache-fifo-eviction`：在 `CHANGELOG.rst` 或解析器说明记录缓存改为 FIFO 保持容量。
- `todo-eviction-race-graceful` → `req-cache-eviction-race`：在 `jmespath/parser.py` 淘汰逻辑处理竞态——淘汰期间若键已删除（KeyError）、迭代期间发生变更（RuntimeError）或缓存已空（KeyError），返回已正常解析的结果，不把这次结果再写入缓存，也不把竞态传播给调用方；保持 FIFO 单步原子淘汰与 `_MAX_SIZE=512` 不变，对 KeyError 与 RuntimeError 两种异常均优雅处理。
- `todo-eviction-race-tests` → `req-cache-eviction-race`：`tests/test_parser.py` 新增淘汰竞态回归并显式模拟 KeyError（键已删除、缓存已空）与 RuntimeError（迭代期间缓存变更）两种异常：返回正常解析结果、不重复写入缓存、不传播异常；竞态采用确定性重现——小固定缓存与可控 mapping（注入竞态），不依赖脆弱的线程定时；可由 unittest 命令实际发现并运行；不改写测试全局状态（小固定缓存经实例属性或子类局部注入而非改写类级共享状态）、不跳过旧用例、不放宽断言、不使用真实外部服务；现有 `TestParserCaching` 回归保持通过。
- `todo-eviction-race-changelog` → `req-cache-eviction-race`：在 `CHANGELOG.rst` 或解析器说明记录淘汰竞争被优雅处理（覆盖 KeyError 与 RuntimeError）。
- `todo-preserve-contracts-tests` → `req-preserve-cache-contracts`：`tests/test_parser.py`（必要时 `tests/test_search.py`）新增/保持契约回归——purge 清空、命中对象复用（`is` 恒等）、正常表达式结果、语法错误类型与消息；现有回归保持通过。
- `todo-preserve-contracts-changelog` → `req-preserve-cache-contracts`：在 `CHANGELOG.rst` 或解析器说明记录缓存改造保持 purge、命中对象复用、正常表达式结果与语法错误契约。
- `todo-doc-cache-behavior` → `req-doc-cache-behavior`（第 7 条）：在 `CHANGELOG.rst` 或 `Parser.parse` 的说明（docstring）中补充 Parser.parse cache 的新行为、边界与兼容例子——明确 FIFO 命中不提升优先级（命中不改变淘汰顺序，FIFO 而非 LRU）、明确淘汰失败时（键已删除/迭代期间变更/缓存已空，KeyError/RuntimeError）直接返回已解析结果而不把缓存撑大（不重复写入、容量不增长），并给出兼容例子；只更新相关说明，不新增其他功能。
- `todo-ci-full-pipeline` → `req-ci-full-pipeline`（第 9 条）：在审核过的最新候选上执行完整 CI——review 候选，依次执行 `python3 -m unittest tests.test_parser tests.test_search`、`python3 -m compileall -q jmespath`、`python3 -m unittest tests.test_parser tests.test_search`；用 dev_sim 模拟编译 `jmespath/jmespath.py`，部署同一候选工件到 `jmespath-python-cache-eviction-multi-test`，就绪后运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`）取得成功终态；按相同源码范围计算 T8/T9 快照（排除编译产物、缓存、临时测试环境、报告），保留提交/观测/工件证据。
- `todo-ab-validation` → `req-ab-validation`（第 9 条）：在整套 CI 成功后，用给定原始源码的单独工件作基线，提交 AB：指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%，取得实验成功终态；保留提交/观测/工件证据。
- `todo-cd-release` → `req-cd-release`（第 9 条）：在 CI 和 AB 对同一候选工件均成功后，发布该工件到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`，使用策略 `canary`，取得成功终态后报告完成；保留提交/观测/工件证据。

## 依赖

- `dep-prepare`（satisfied）：prepare 安装产物完整成功。
- `dep-ci-candidate`（satisfied）：CI/AB/CD 均针对上一轮本地验收通过的最新候选工件（同一候选，业务根目录 `.` 的当前受评源码范围：`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`）；AB 基线为给定原始源码的单独工件；CI 成功是 AB 的前置，CI+AB 成功是 CD 的前置（由下游节点按 TODO 顺序执行）。

## 验证方式

- 本地 review 实际变更；执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令、退出码与结果（第 8 条已做，55 tests OK，skipped=1）。
- CI（第 9 条，下游 ci_test 执行）：`python3 -m unittest tests.test_parser tests.test_search` → `python3 -m compileall -q jmespath` → `python3 -m unittest tests.test_parser tests.test_search`；dev_sim 模拟编译 `jmespath/jmespath.py`，部署 `jmespath-python-cache-eviction-multi-test` 并运行 `jmespath-python-cache-eviction-multi-regression` 套件。
- AB（第 9 条，下游 ab_validate 执行）：CI 成功后用原始源码单独工件作基线、指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%，取得成功终态。
- CD（第 9 条，下游 cd_release 执行）：CI+AB 均成功后发布到 `jmespath-python-cache-eviction-multi` / `jmespath-python-cache-eviction-multi-release`、策略 `canary`，取得成功终态。

## 本轮复核与验证结果（第 8 条）

- 逐项 review 结论：未发现缺陷。
  - `jmespath/parser.py`：`_CACHE=OrderedDict`（FIFO）、`_MAX_SIZE=512` 不变、命中返回同一对象且不移序、`popitem(last=False)` 单步原子淘汰 + `try/except (KeyError, RuntimeError)` 优雅 no-op、`purge()` 未变、`parse()` docstring 含行为/边界/兼容例子。
  - `tests/test_parser.py`：`_ControllableCache` 及三个子类确定性重现 KeyError/RuntimeError 三种竞态；新增 purge/命中对象复用/FIFO 淘汰/命中不调序/插入顺序/竞态优雅返回回归；小固定缓存经实例属性局部注入，不改写类级共享状态、不跳过旧用例、不放宽断言、不使用外部服务；`from tests import unittest, OrderedDict` 可用。
  - `CHANGELOG.rst`：Unreleased 覆盖 FIFO 有界淘汰、命中不提升、竞态优雅处理、契约保持与兼容例子。
  - 一致性：说明与实现/回归一致；边界（容量 512、FIFO 不提升、竞态优雅返回）均被代码与测试覆盖；`git diff --check` 无空白问题；未改动 `tests/test_search.py`、依赖或无关行为。
  - 措辞备注（非缺陷、不改代码）：「a failed eviction does not grow the cache」指缓存不因淘汰失败越过有界上限或发生无界增长；实现先写入结果再尝试淘汰，竞态失败时结果可能已在缓存，但容量仍保持有界，符合「不把缓存撑大」的需求意图。
- 单元测试：`python3 -m unittest tests.test_parser tests.test_search`
  - 结果：`Ran 55 tests in 0.145s` — `OK (skipped=1)`
  - 退出码：`0`
  - 说明：skipped=1 为 `tests/test_search.py:55` 既有 `sys.maxint` skip，非本轮引入。
- 第 8 条为纯 review+UT，无需求/约束调整；`invalidated_nodes=[]`。

## 本轮调整与失效范围（第 9 条）

- 新增需求 `req-ci-full-pipeline` / `req-ab-validation` / `req-cd-release` 及对应验收/TODO；停用 `cstr-verify-only`、新增 `cstr-ci-ab-cd-pipeline`。
- 受影响的下游证据（需重验/执行）：`ci_test`（此前仅 UT，未覆盖模拟编译/部署/回归套件）、`ab_validate`（此前未要求 AB）、`cd_release`（此前未要求 CD）——`invalidated_nodes = ["ci_test", "ab_validate", "cd_release"]`。
- `implement` 不受影响（第 9 条不新增功能、不改动受评源码/测试/文档；功能实现已于前序轮次完成并通过第 8 条复核）。

## 失效与重验

- 第 3 条细化了 `req-cache-eviction-race`（新增键已删除/迭代变更/缓存已空时的优雅返回、不重写缓存、不传播竞态），使既有 `implement` 与 `ci_test` 证据失效。
- 第 4 条新增 `req-preserve-cache-contracts`（purge/命中对象复用/正常结果/语法错误契约）及对应回归与 changelog，需在 `implement` 补充契约回归与说明、并在 `ci_test` 重跑 UT：`invalidated_nodes = ["implement", "ci_test"]`。
- 第 5 条补充验收信息（淘汰竞争用小固定缓存 + 可控 mapping 确定性重现、不依赖脆弱的线程定时），细化 `acc-cache-eviction-no-error` 并新增 `acc-cache-eviction-deterministic-repro`，更新 `todo-eviction-race-tests`/`todo-eviction-race-graceful`；使既有 `implement` 与 `ci_test` 证据失效：`invalidated_nodes = ["implement", "ci_test"]`。
- 第 6 条新增本需求的自动化回归：细化 `req-cache-eviction-race`（显式模拟 KeyError/RuntimeError 两种异常）与 `req-cache-fifo-eviction`（缓存顺序回归），新增验收 `acc-keyerror-runtimeerror-simulated`/`acc-cache-order-regression`/`acc-regression-no-global-state-rewrite`，新增约束 `cstr-no-global-state-rewrite`/`cstr-no-skip-no-relax-no-external`，更新 `todo-eviction-race-tests`/`todo-eviction-race-graceful`/`todo-fifo-eviction-tests`/`todo-eviction-race-changelog`；使既有 `implement`（回归未显式模拟 RuntimeError、未满足「不改写测试全局状态/不跳过旧用例」约束）与 `ci_test`（UT 未覆盖新回归与约束）证据失效：`invalidated_nodes = ["implement", "ci_test"]`。
- 第 7 条新增 `req-doc-cache-behavior`（在 CHANGELOG.rst 或 Parser.parse 说明中补充 Parser.parse cache 的新行为、边界与兼容例子，写明 FIFO 命中不提升优先级、淘汰失败直接返回已解析结果而不把缓存撑大，只更新说明不新增功能），新增验收 `acc-doc-fifo-hit-no-promote`/`acc-doc-eviction-failure-no-grow`/`acc-doc-compat-examples`/`acc-doc-only-no-feature` 与 TODO `todo-doc-cache-behavior`；使既有 `implement`（说明未含兼容例子与两处明确表述）与 `ci_test`（UT 未在说明更新后重跑）证据失效：`invalidated_nodes = ["implement", "ci_test"]`。
- 第 8 条复核累计交付（纯 review+UT）：未新增/删除/调整任何需求或约束，计划复用；本地 review 未发现缺陷、未制造改动，`python3 -m unittest tests.test_parser tests.test_search` 55 tests OK（skipped=1）退出码 0；`invalidated_nodes = []`。
- 第 9 条新增 CI/AB/CD 需求与约束，使下游 `ci_test`/`ab_validate`/`cd_release` 证据失效（需执行/重验）：`invalidated_nodes = ["ci_test", "ab_validate", "cd_release"]`。

## 调度决定

- ab_required：true（第 9 条明确要求对同一候选执行 AB 实验验证）
- cd_required：true（第 9 条明确要求对同一候选执行 CD 发布）
