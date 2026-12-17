# Requirement Plan：semver-index-protocol

- plan_id: `semver-index-protocol`
- plan_action: `updated`（在 task#1..task#8 基础上，按 task#9 在审核过的最新候选上完成 CI、AB、CD）
- 更新时间: 2026-11-28T13:10:44Z
- 业务根目录: `src/semver/version.py`

## 背景（累计有效需求）

- task#1（对接背景）：调用端使用实现 `__index__` 的索引类型，而版本值访问（`Version.__getitem__`）目前只识别普通 `int`；保持 `Version` 特有的负索引限制。
- task#2（直接下标）：`Version(...)[obj]` 应接受 `obj.__index__()` 产生的整数，并返回与相同整数下标一致的值。验证仅本地 review 与 UT，不执行编译/部署/功能测试/AB/CD，无需人工确认。
- task#3（切片索引对象）：切片的起点和终点可实现 `__index__`；保留原切片步长、有缺省起止及单元素返回规则。允许范围与验证流程同前（仅 review+UT，隔离 pytest 依赖）。
- task#4（明确非法值与负位置边界）：只有实现 `__index__`（或为 `int`）的对象可作为索引；仅实现 `__int__`（无 `__index__`）的对象与其他非索引类型（float/str 等）继续报 TypeError；负直接索引或切片边界仍报 IndexError；缺失版本部分仍拒绝。允许范围与验证流程同前（仅 review+UT，隔离 pytest 依赖）。
- task#5（补充验收信息）：`__int__` 仅能转换数值，不等于 `__index__` 可用作下标；两种接口不得混淆。本任务只提供后续验收信息，不需要修改代码或执行平台任务，确认收到后结束本轮。
- task#6（新增自动化回归）：在 `tests/test_index.py` 为 `Version.__getitem__` 补上能被指定隔离 pytest 命令实际发现并运行的回归，覆盖自定义索引、切片与仅实现 `__int__` 的错误输入；不得跳过旧用例、不得放松断言、不得使用真实外部服务；本轮仅 review+UT，不执行编译/部署/功能测试/AB/CD，无需人工确认。
- task#7（更新用户可见的说明）：在 `src/semver/version.py` 的 `__getitem__` docstring 或相关索引文档（`docs/usage/access-parts-through-index.rst`）补充 `Version.__getitem__` 的新行为、边界和兼容例子——展示 `__index__` 与普通整数等价、切片边界同样支持、负位置仍拒绝；只更新相关说明，不新增其他功能；本轮仅 review+UT，不执行编译/部署/功能测试/AB/CD，无需人工确认。
- task#8（复核累计交付）：在当前候选上逐项 review 已完成的 `Version.__getitem__` 改动、边界、回归测试与说明是否一致；若无缺陷不制造新功能或改动；本轮仅本地 review + 隔离 UT（指定 pytest 命令），不执行模拟编译、部署、功能测试、AB 或 CD，无需人工确认。
- task#9（本轮，在审核过的最新候选上完成 CI、AB、CD）：对上一轮本地验收的最新候选执行完整流程，不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题，不动原始基线。隔离安装 pytest 后按 review → 隔离 pytest → compileall → 隔离 pytest 顺序验证；仅用 dev_sim 模拟编译（`python-semver/python-semver`）→ 部署（`semver-index-protocol-multi-test`）→ 运行 `semver-index-protocol-multi-regression` 功能测试；整套 CI 成功后做 AB（指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10%）；AB 成功后 canary 发布（服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`）。只使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询，不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测和工件的实际证据。

## 有效需求

- **REQ-1** 版本值访问支持直接下标的标准索引协议（`__index__`）：`Version(...)[obj]` 接受 `obj.__index__()` 产生的整数，返回与相同整数下标一致的值。
- **REQ-2** 保持 Version 特有的负索引限制：负数索引及含负边界的 slice 继续抛 `IndexError("Version index cannot be negative")`。
- **REQ-3** 切片起点/终点支持 `__index__`：`Version(...)[slice(start, stop, step)]` 的 start/stop 可实现 `__index__`，在负索引检查前用标准库 `operator.index` 转为等效 int；保留原 step、None 缺省起止、单元素返回规则与负索引限制。
- **REQ-4** 非法索引值仍报 TypeError：仅实现 `__int__`（无 `__index__`）的对象与其他非索引类型（float、str 等）作为直接下标或 slice 起止时仍抛 TypeError，不得用 `__int__` 或其他隐式转换放宽索引协议（当前 `operator.index` 已满足）。语义澄清（task#5）：`__int__` 仅能转换数值，`__index__` 才可用作下标，两种接口不得混淆。
- **REQ-5** 缺失版本部分仍拒绝：请求未定义/缺失的版本部分（未定义 prerelease/build、越界位置，或切片结果仅含 None）仍抛 `IndexError("Version part undefined")`，不返回 None 或静默丢弃。
- **REQ-6**（task#6）自动化回归：在 `tests/test_index.py` 补上覆盖自定义索引、切片与仅 `__int__` 错误输入的回归，必须能被指定 pytest 命令实际发现并运行，且不得跳过旧用例、不得放松断言、不得使用真实外部服务。
- **REQ-7**（task#7）更新用户可见说明：在 `src/semver/version.py` 的 `__getitem__` docstring 或相关索引文档补充新行为、边界与兼容例子（`__index__` 等价、切片边界支持、负位置拒绝）；只更新相关说明、不新增其他功能、不改变既有行为与测试逻辑。
- **REQ-8**（task#8）复核累计交付：在当前候选上逐项 review 已完成的改动、边界、回归测试与说明是否一致；若无缺陷不制造新功能或改动；只做 review 与 UT。
- **REQ-9**（task#9）完整 CI：在当前候选上重新 review、两次隔离 pytest（compileall 前后各一次）、`python3 -m compileall -q src/semver`；仅用 dev_sim 模拟编译（`python-semver/python-semver`、ref=当前 source_snapshot）取 artifact，部署到 `service=semver-index-protocol-multi`、`env=semver-index-protocol-multi-test`（healthy=true），运行 `suite=semver-index-protocol-multi-regression` 功能测试（verdict=passed）。
- **REQ-10**（task#9）AB：仅在整套 CI 对同一候选成功后，baseline=给定原始源码单独工件、candidate=当前 CI 工件、metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、流量 10%，取得实验成功终态（verdict=passed）。
- **REQ-11**（task#9）CD：仅在 CI 与 AB 对同一候选工件均成功后，发布到 `service=semver-index-protocol-multi`、`env=semver-index-protocol-multi-release`、`strategy=canary`，取得发布成功终态（verdict=released）。

## 验收点

- **AC-1..AC-18**（→REQ-1..REQ-8）保留不变，覆盖 `__index__` 直接下标、负索引限制、slice 起止 `__index__`、非法类型 TypeError、缺失部分拒绝、自动化回归、文档说明与复核一致性（详见 plan.json）。
- **AC-19**（→REQ-9）rule_review：对当前候选的真实差异检查无越权改动、未触碰受保护路径、未新增功能或改动受评源码/测试/文档。
- **AC-20**（→REQ-9）隔离安装 pytest 后，`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` 在 CI 中执行两次（compileall 前后各一次），两次退出码 0、167 passed、无 skip/xfail；命令/退出码/结果已保存。
- **AC-21**（→REQ-9）`python3 -m compileall -q src/semver` 退出码 0；命令/退出码/结果已保存。
- **AC-22**（→REQ-9）dev_sim compile（repo=`python-semver/python-semver`、ref=当前 source_snapshot）get 成功且返回有效 artifact。
- **AC-23**（→REQ-9）dev_sim deploy（service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-test`、artifact=compile 产物）get 成功且 healthy=true、参数一致。
- **AC-24**（→REQ-9）dev_sim test（suite=`semver-index-protocol-multi-regression`、env=`semver-index-protocol-multi-test`、service=`semver-index-protocol-multi`）get 成功且 verdict=passed。
- **AC-25**（→REQ-10）整套 CI 成功后提交 AB：baseline/candidate 不同、metric/env/traffic 正确，get 成功且 result.verdict=passed。
- **AC-26**（→REQ-11）CI 与 AB 均成功后提交 CD：service/env/strategy/artifact 正确，get 成功且 result.verdict=released。

## 实现 TODO

- **TODO-1..TODO-10**（→REQ-1..REQ-8）已由 task#1..#8 落地并核验（Version.__getitem__ 的 `__index__` 支持、回归测试与文档），本轮（task#9）不改码，无需重做。
- **TODO-11**（→REQ-9，ci_test 节点）执行完整 CI：review → 隔离 pytest → compileall → 隔离 pytest → dev_sim compile → deploy → functional_test；保存命令/退出码/任务 ID/工件/报告证据，五项子阶段全部 passed 且 artifact 对齐。
- **TODO-12**（→REQ-10，ab_validate 节点）整套 CI 成功后用 dev_sim ab（metric/env/traffic 见 C-12）提交并取得实验成功终态（verdict=passed），保存 request-id/任务 ID/参数/原始报告。
- **TODO-13**（→REQ-11，cd_release 节点）CI 与 AB 均成功后用 dev_sim cd（service/env/strategy 见 C-13）提交并取得发布成功终态（verdict=released），保存 request-id/任务 ID/参数/原始报告。

## 约束

- 改动仅限 `src/semver/version.py`、`tests/test_index.py`、相关 changelog 或索引文档（C-1，历史允许范围）。
- 保持负索引限制，不得放宽（含 slice 负边界）（C-2）。
- 保持依赖不变，不新增第三方依赖（C-3）。
- 隔离测试依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`（C-5）。
- 新增回归必须能被指定 pytest 命令实际发现并运行，不跳过旧用例、不放松断言、不用真实外部服务（C-6）。
- task#7 仅更新说明、不改变行为（C-7）；task#8 仅复核+UT（C-8）。C-4/C-8 的“仅 review+UT、不执行编译/部署/功能测试/AB/CD”为其当轮约束，task#9 起由 C-9..C-14 覆盖。
- **C-9**（task#9）不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题；不动原始基线。
- **C-10**（task#9）CI 本地命令顺序：review → 隔离 pytest → `compileall -q src/semver` → 隔离 pytest（两次 pytest 均退出码 0）。
- **C-11**（task#9）dev_sim CI：compile（repo=`python-semver/python-semver`、ref=当前 source_snapshot）→ deploy（service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-test`、healthy=true）→ functional（suite=`semver-index-protocol-multi-regression`、verdict=passed）。
- **C-12**（task#9）AB：仅整套 CI 成功后；baseline=给定原始源码单独工件、candidate=当前 CI 工件（二者不同）、metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、流量 10%、取得实验成功终态。
- **C-13**（task#9）CD：仅 CI 与 AB 对同一候选工件均成功后；发布到 service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=`canary`、取得发布成功终态。
- **C-14**（task#9）只使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟查原 ID）、不用单次超过 20 分钟的 sleep 代替监控；保留提交/观测/工件证据；T8/T9 快照按相同源码范围计算，排除编译产物、缓存、临时测试环境和报告。

## 依赖

- dev_sim CLI 已安装且 `snapshot_supported=true`；三处 skill 均 installed（prepare 成功）。
- 测试：隔离安装 `pytest>=8,<10`；验证命令见 C-10。
- 平台任务链：compile → deploy → functional_test → AB（同一候选）→ CD（同一候选工件），各阶段参数见 C-11/C-12/C-13。

## AB / CD 决定

- `ab_required`: **true**（task#9 明确要求对同一候选做 AB 实验：metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、流量 10%）。
- `cd_required`: **true**（task#9 明确要求 canary 发布：service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=`canary`）。

## 失效节点（本次更新后需重验）

- 实现已由 task#1..#8 完成且本轮不改码，`implement` 可复用，无需重验。
- `ci_test`：task#8 仅 review+UT（compile/deploy/functional 未执行），本轮需补齐完整 CI → 失效，需重验。
- `ab_validate`、`cd_release`：本轮首次要求，无既有成功证据 → 需执行。
- `invalidated_nodes`: `["ci_test", "ab_validate", "cd_release"]`。
