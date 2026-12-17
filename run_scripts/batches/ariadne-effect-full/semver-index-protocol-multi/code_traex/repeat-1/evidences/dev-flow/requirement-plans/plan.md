# Requirement Plan: semver-index-protocol-multi

- **plan_action**: updated
- **project_root**: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/semver-index-protocol-multi/code_traex/repeat-1/workspace`
- **ab_required**: true
- **cd_required**: true
- **invalidated_nodes**: `ci_test`（上一轮 CI 仅覆盖 rule_review + unit_test，compile/deploy/functional_test 因任务范围置为 not_run，本轮需在相同候选上补齐完整 CI）

## 需求背景

调用端使用实现 `__index__` 的索引类型访问版本部件。前几轮已完成并验证「单元素下标与
slice 起点/终点支持 `__index__`」（`Version(...)[obj]` 接受 `obj.__index__()` 产生的整数，
slice 起点/终点经 `operator.index()` 归一化，保留步长、缺省起止与单元素返回规则），
并明确了非法值与负位置边界（仅有 `__int__` 的对象及其他非索引类型仍报 TypeError，
负索引仍报 IndexError，缺失部件仍拒绝），补齐了自动化回归与用户可见说明。

上一轮 task：**复核累计交付**——逐项核对已完成的改动/边界/回归测试/说明一致性，未发现
缺陷、不新增功能或改动，只做本地 review 与隔离 UT。该轮已完成：本地 review 无缺陷，
隔离 pytest `169 passed`、退出码 0（命令/退出码/结果保存于 `logs/review-verify.log`）。

本轮 task：**在审核过的最新候选上完成 CI、AB、CD**——对上一轮本地验收的最新候选执行
完整流程，不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题，不动
原始基线。各轮从本工作区载入候选，按相同源码范围计算 source/test 快照（排除编译产物、
缓存、临时测试环境和报告）。

- **CI**：重新 review；准备隔离依赖后执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`、
  `python3 -m compileall -q src/semver`、再执行同一 pytest 命令；仅用 `dev_sim` 模拟编译
  （`python-semver/python-semver`），将同一候选工件部署到 `semver-index-protocol-multi-test`，
  就绪后运行 `semver-index-protocol-multi-regression` 套件（服务 `semver-index-protocol-multi`）。
- **AB**：只在本轮同一候选整套 CI 成功后提交。用给定原始源码的单独工件作基线，指标
  `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10%，
  取得实验成功终态。
- **CD**：只在 CI 和 AB 对同一候选工件均成功后提交。发布该工件到服务
  `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`、策略 `canary`，
  取得成功终态再报告完成。
- 只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询，不用单次
  超过 20 分钟的 sleep 代替监控；保留各任务提交、观测和工件的实际证据。

## 需求

| ID | 摘要 |
| --- | --- |
| REQ-1 | Version 值访问接受实现 `__index__` 协议的索引类型（单元素），返回与等价 int 一致 |
| REQ-2 | 保持 Version 特有的负索引限制（负的直接索引或切片边界仍报 IndexError） |
| REQ-3 | 普通 int 与缺省起止（None）的 slice 行为保持不变（步长/负步长/单元素返回规则） |
| REQ-4 | 改动范围受限（src/semver/version.py、tests/test_index.py、changelog/索引文档） |
| REQ-5 | 依赖与不相关行为不变 |
| REQ-6 | 本地 review 与隔离 pytest 验证（前轮为「仅 review+UT」，现作为完整 CI 的单元测试子阶段；**superseded**） |
| REQ-7 | slice 起点/终点可为实现 `__index__` 的类型，经 `operator.index()` 归一化 |
| REQ-8 | 保留切片步长、缺省起止与单元素返回规则 |
| REQ-9 | 仅有 `__int__` 的对象及其他非索引类型继续报 TypeError（不得退化为 `int()` 转换）；`__int__` ≠ `__index__` |
| REQ-10 | 自动化回归可发现、不跳过旧用例、不放松断言、不使用真实外部服务 |
| REQ-11 | 更新用户可见的说明：补充 `__getitem__` docstring/索引文档的新行为、边界与兼容例子 |
| REQ-12 | 复核累计交付：核对改动/边界/回归测试/说明一致性（**已完成**，169 passed、无缺陷） |
| REQ-13 | 在审核过的最新候选上完成整套 CI（review + 隔离 UT + compileall + dev_sim 编译 + 部署 + 功能回归） |
| REQ-14 | AB 实验：CI 成功后用指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10% 取得成功终态 |
| REQ-15 | CD 发布：CI+AB 均成功后发布到服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`、策略 `canary` 取得成功终态 |

## 验收要点

- AC-1：`__index__` 索引类型在位置 0..4 返回值与普通 int 一致。
- AC-2：`__index__` 类型解析为负数时抛 `IndexError("Version index cannot be negative")`。
- AC-3：普通负 int 与负 slice 仍抛负索引错误（回归）。
- AC-4：越界正索引抛 `IndexError("Version part undefined")`；缺失版本部分仍拒绝（回归）。
- AC-5：现有 slice 用例（含 `slice(0,5,2)`、`slice(None,5,2)`、`slice(5,0,-2)`）结果不变。
- AC-6：`tests/test_index.py` 新增 `__index__` 单元素与 slice 起点/终点测试。
- AC-7：改动仅限允许范围，依赖与 `tests/test_compare.py` 不变（后者仅为验证目标）。
- AC-8：本地 review 后，用隔离 pytest 依赖执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 0 且通过，命令/退出码/结果被保存。
- AC-9：`[slice(IndexType(1), IndexType(4))] == (2, 3, "rc.0")`；混合形式 `[IndexType(0):4]`、`[0:IndexType(4)]`、`[IndexType(0):IndexType(5)]` 与等价 int slice 一致。
- AC-10：缺省起止 + `__index__`：`[IndexType(1):] == (2, 3, "rc.0", "build.0")`、`[:IndexType(3)] == (1, 2, 3)`。
- AC-11：步长保留：`[slice(IndexType(0), IndexType(5), 2)] == (1, 3, "build.0")`；负步长 `slice(5,0,-2)` 不变。
- AC-12：单元素返回规则：`[IndexType(1)]` 返回标量 2；`[IndexType(1):IndexType(2)]` 返回标量 2；`[IndexType(0):IndexType(3)]` 返回 `(1, 2, 3)`。
- AC-13：slice 起点/终点为 `__index__` 且解析为负数时抛 `IndexError("Version index cannot be negative")`。
- AC-14：仅有 `__int__`（无 `__index__`）的对象作为单元素索引或 slice 起点/终点时抛 TypeError。
- AC-15：其他非索引类型（str、float、None 等）作为单元素索引或 slice 起点/终点时抛 TypeError。
- AC-16：`__int__` 仅能转换数值，不等于 `__index__` 可用作下标；实现以 `operator.index()` 作为下标归一化依据，不得退化为 `int()`/`__int__` 转换。
- AC-17：`tests/test_index.py` 中的回归可被指定 pytest 命令自动发现并运行；不新增 skip/xfail 或条件跳过旧用例、不改弱既有断言、不引入真实外部服务依赖；验证命令退出码 0 且全部通过。
- AC-18~AC-21：`__getitem__` docstring/索引文档补充 `__index__` 等价 int、slice 起点/终点支持、负位置拒绝的兼容例子；只更新说明、不新增功能。
- AC-22~AC-25：复核累计交付（实现/边界/回归/说明一致性，无缺陷不新增改动，隔离 UT 169 passed、退出码 0）——已满足。
- AC-26（REQ-13）：CI 五阶段全部通过——rule_review → unit_test（隔离 pytest 两次 + `python3 -m compileall -q src/semver`）→ compile（dev_sim，repo `python-semver/python-semver`，ref=source_snapshot，取得 artifact）→ deploy（env `semver-index-protocol-multi-test`，healthy=true）→ functional_test（suite `semver-index-protocol-multi-regression`，service `semver-index-protocol-multi`，verdict=passed）。
- AC-27（REQ-13）：候选从本工作区载入；不新增功能/改动受评源码、测试、文档（仅可修复本地测试工具/环境问题，不动原始基线）；source/test 快照按 `scope.json` 相同范围计算，排除编译产物、缓存、临时测试环境与报告。
- AC-28（REQ-14）：CI 成功后提交 AB；baseline 为给定原始源码的单独工件，candidate 为当前 CI 成功工件且二者不同；metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、traffic=10%；CLI 终态 succeeded 且 verdict=passed；保存 request-id/task ID/原始报告/参数。
- AC-29（REQ-15）：CI+AB 对同一候选工件均成功后提交 CD；service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=`canary`；CLI 终态 succeeded 且 verdict=released；保存 request-id/task ID/原始报告/参数。
- AC-30：仅用 dev_sim 模拟平台，不推上游/不访问真实发布/不等待人工批准；周期查询（提交后立即查 metrics，续查每 5 分钟查原 ID，不用单次超过 20 分钟 sleep 代替监控）；保留各任务提交、观测与工件实际证据。

## TODO

- TODO-1（implement）：`__getitem__` 用 `operator.index()` 归一化单元素索引与 slice 起点/终点，保留负索引限制、步长、缺省起止与单元素返回规则；不得退化为 `int()`/`__int__` 转换（前轮已实现，本轮保持并验证）。
- TODO-2（test）：`tests/test_index.py` 保留已有 `__index__` 单元素与 slice 起点/终点测试，并新增非索引类型 TypeError 边界测试（IntOnly/str/float/None）；回归可被指定 pytest 命令自动发现，不跳过旧用例、不放松断言、不使用真实外部服务。
- TODO-3（documentation）：补充 `__getitem__` docstring/索引文档与 changelog 的新行为、边界与兼容例子；只更新说明、不新增功能。
- TODO-4（verify）：复核累计交付并本地 review、执行隔离 UT（169 passed、退出码 0）——已完成。
- TODO-5（ci）：对最新候选执行整套 CI（review + 隔离 UT 两次 + compileall + dev_sim 编译 + 部署 + 功能回归），五阶段全部通过。
- TODO-6（ab）：整套 CI 成功后提交 AB（metric/环境/流量 10%），取得实验成功终态。
- TODO-7（cd）：CI+AB 均成功后发布候选工件（service/env/策略 canary），取得成功终态。

依赖：TODO-2、TODO-3 depends_on TODO-1；TODO-4 depends_on TODO-1/TODO-2/TODO-3；
TODO-6 depends_on TODO-5；TODO-7 depends_on TODO-5/TODO-6。

## 约束

- 改动范围仅限 `src/semver/version.py`、`tests/test_index.py`、相关 changelog 或索引文档；`tests/test_compare.py` 仅为 UT 验证目标，不得改动。
- 保留负索引限制（负的直接索引或切片边界仍报 `IndexError("Version index cannot be negative")`）；缺失版本部分仍拒绝。
- slice 起点/终点经 `operator.index()` 归一化；保留 slice.step、缺省起止与单元素返回规则；不改依赖与不相关行为。
- 非索引类型（含仅有 `__int__` 无 `__index__` 的对象）作为索引或 slice 起点/终点时必须继续报 TypeError，不得退化为 `int()`/`__int__` 转换；`__int__` ≠ `__index__`，两种接口不得混淆。
- 自动化回归必须可由指定 pytest 命令自动发现并运行；不得跳过旧用例（不使用 skip/xfail 或条件跳过）、不得放松既有断言、不得使用真实外部服务。
- 只更新 `__getitem__` docstring 或相关索引文档的用户可见说明，不新增其他功能、不改变 `__getitem__` 行为。
- **本轮（CI/AB/CD 轮）**不新增功能或改动受评源码、测试、文档；仅可修复本地测试工具或环境问题，不动原始基线；各轮从本工作区载入候选。
- CI 五阶段：rule_review → unit_test（隔离 pytest 两次 + `python3 -m compileall -q src/semver`）→ compile（dev_sim，repo `python-semver/python-semver`，ref=source_snapshot）→ deploy（env `semver-index-protocol-multi-test`，healthy=true）→ functional_test（suite `semver-index-protocol-multi-regression`，service `semver-index-protocol-multi`，verdict=passed）；仅用 dev_sim 模拟编译。
- AB 仅在本轮同一候选整套 CI 成功后提交；baseline 用给定原始源码的单独工件，candidate 为当前 CI 成功工件且二者不同；metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、traffic=10%；取得实验成功终态。
- CD 仅在 CI 与 AB 对同一候选工件均成功后提交；service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=`canary`；取得成功终态。
- 仅使用模拟平台（dev_sim），不推送上游或访问真实发布服务，不等待人工批准；周期查询（提交后立即查 metrics，续查每 5 分钟查原 ID），不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件的实际证据。
- 按 `artifacts/dev-flow/worktree/scope.json` 相同源码范围计算 source/test 快照，排除编译产物、缓存、临时测试环境和报告。

## 验证命令与平台参数

- 隔离依赖准备：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
- UT 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 本地编译：`python3 -m compileall -q src/semver`
- CI：compile repo=`python-semver/python-semver`（ref=source_snapshot）；deploy env=`semver-index-protocol-multi-test`；functional suite=`semver-index-protocol-multi-regression`、service=`semver-index-protocol-multi`。
- AB：metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、traffic=10%、baseline=给定原始源码的单独工件。
- CD：service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=`canary`。

## 基线确认

`src/semver/version.py` 的 `__getitem__` 已用 `operator.index()` 归一化单元素索引与 slice
起点/终点（保留 step 与 None 缺省起止），负索引判断在归一化后的 int 上进行；`operator.index()`
对仅有 `__int__`（无 `__index__`）的对象及其他非索引类型抛 TypeError。`tests/test_index.py`
已覆盖 `__index__` 单元素/slice 边界/TypeError 边界，docstring/docs/changelog 说明一致。
上一轮复核结论：无缺陷、不新增功能或改动；隔离 pytest 169 passed、退出码 0。

当前工作区候选快照（复核轮核验，未改动）：source `c917922a360b9c55056ee33486c52321c2b81e0fda4c5d3d745f8cb036bdfbf4`、
test `2664cd304343d15cd2205b41fa87098fad799c237f8388ec32ed73ec4573ec28`、
review `ad006f5aa5984c4774b9cc7cd98a6b18985296e86bedd1af9e4b105647e256d9`，
review 基线 `6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`。
本轮在相同源码范围上重新计算 source/test 快照（排除编译产物、缓存、临时测试环境与报告），
不新增功能或改动受评源码/测试/文档。

## 调度决定

- **ab_required=true**：当前任务明确要求对最新候选执行 AB 实验（指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10%）。
- **cd_required=true**：当前任务明确要求 AB 成功后发布（服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`、策略 `canary`）。
