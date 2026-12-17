# 需求与执行计划：Version 下标协议（直接下标 + slice 起止 __index__ + 非法值/负位置边界 + 自动化回归 + 用户可见说明 + 全量 CI/AB/CD）

- Plan ID：`semver-index-protocol`
- Revision：6（updated）
- 状态：active
- 更新时间：2026-12-06T09:16:50Z
- 业务根目录：`.`（python-semver 工作区）

## 1. 本轮目标

1. `Version(...)[obj]` 对实现 `__index__` 的对象 `obj`，使用 `obj.__index__()` 产生的整数作为下标，返回与相同整数下标一致的值。
2. `Version(...)[s]` 对 `slice` 对象 `s`，其起点 `s.start` 与终点 `s.stop` 若实现 `__index__`，通过其 `__index__()` 归一化为整数后再按原有切片语义处理；保留原切片步长、缺省起止（start/stop 默认值）以及单元素返回规则。
3. 延续 Version 特有的负索引限制：直接 int/`__index__` 负下标、以及 slice 起止（含经 `__index__` 归一化后）为负时，均抛 `IndexError: Version index cannot be negative`，不做 Python 序列式负索引回绕；slice 的 step 不受负索引限制。
4. 明确非法值与负位置边界：仅实现 `__int__` 的对象和其他非索引类型（如 float、str）在直接下标或作为 slice 起止时继续抛 `TypeError`；缺失（越界/未定义）版本部分继续抛 `IndexError: Version part undefined`，不返回 None、不静默跳过。
5. 新增本需求的自动化回归：在 `tests/test_index.py` 落地可由指定隔离 UT 命令实际发现并运行的回归，覆盖自定义索引（含 slice 起止 `__index__`）与仅实现 `__int__` 的错误输入；不跳过旧用例、不放松断言、不使用真实外部服务。
6. 更新用户可见的说明：在 `src/semver/version.py` 的 `Version.__getitem__` docstring 或相关索引文档补充新行为、边界与兼容例子，展示 `__index__` 对象与普通整数下标等价、slice 起止 `__index__` 归一化、负位置仍拒绝；仅更新相关说明，不新增其他功能。
7. 在审核过的最新候选上完成全量 CI：不新增功能、不改动受评源码/测试/文档（可修复本地测试工具或环境问题、不动原始基线）；依次执行 rule_review、unit_test（隔离命令，compileall 前后各一次）、simulated_compile（本地 `python3 -m compileall -q src/semver` + 仅用 dev_sim 模拟编译 `python-semver/python-semver`）、deploy（同一候选工件部署到 `semver-index-protocol-multi-test` 并就绪）、functional_test（运行 `semver-index-protocol-multi-regression` 套件，服务 `semver-index-protocol-multi`）；按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境与报告。
8. 对同一候选执行 AB 实验验证（本轮要求）：仅在同一候选整套 CI 成功后提交；以给定原始源码的单独工件作基线、同一候选工件作候选，指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10%，取得实验成功终态（`verdict=passed`）。
9. 对同一候选执行 canary 发布（本轮要求）：仅在 CI 与 AB 对同一候选工件均成功后提交；发布到服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`、策略 `canary`，取得发布成功终态（`verdict=released`）。
10. 仅使用模拟平台（dev_sim），不推送上游、不访问真实发布服务、不等待人工批准；周期查询监控（统一每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件的实际证据。

本阶段只产出需求分析、验收标准与实现/测试/文档/CI/AB/CD TODO；不执行代码实现、测试、CI/AB/CD 平台任务。

## 2. 背景与基线

调用端使用实现 `__index__` 的索引类型，而版本值访问目前只识别普通 `int`。原始基线 `Version.__getitem__` 只把 `isinstance(index, int)` 的直接下标转换为 slice。前序轮次已落地直接下标 `__index__` 与 slice 起止 `__index__` 归一化；本轮进一步把「非法值 TypeError」「负位置 IndexError」「缺失版本部分拒绝」固化为显式验收要求，并要求在审核过的最新候选上完成全量 CI、AB 与 CD。

当前工作区（直接下标与 slice 起止均已归一化）只读探针（见 `logs/analysis.md`）：

| 表达式 | 结果 |
| --- | --- |
| `v[0..4]` | `1, 2, 3, 'rc.0', 'build.0'` |
| `v[-1]` / `v[slice(-1, 2)]` / `v[slice(0, -1)]` | `IndexError: Version index cannot be negative` |
| `v[IndexLike(-1)]` | `IndexError: Version index cannot be negative` |
| `v[IntOnly()]` / `v[1.5]` / `v['1']` | `TypeError: '...' object cannot be interpreted as an integer` |
| `v[slice(IntOnly(), 2)]` / `v[slice(0, IntOnly())]` / `v[slice(0, 1.5)]` | `TypeError: '...' object cannot be interpreted as an integer` |
| `v[3]` / `v[4]` / `v[slice(3, 4)]` / `v[slice(4, 5)]` | `IndexError: Version part undefined` |

其中 `IndexLike` 为仅实现 `__index__` 的类型，`IntOnly` 为仅实现 `__int__` 的类型。

## 3. 需求

- **REQ-001 直接下标支持标准索引协议**：`Version(...)[obj]` 接受实现 `__index__` 的对象，非负结果与相同整数下标返回值完全一致（0..4 对应 major/minor/patch/prerelease/build，越界与未定义部分保持既有错误）；下标必须来自 `obj.__index__()`，而非 `int(obj)`/`__int__()`。
- **REQ-002 保留负索引限制**：`obj.__index__()` 返回负数时抛 `IndexError('Version index cannot be negative')`，不做负索引回绕；既有负 int / 负 slice 拒绝行为不变。
- **REQ-003 保持既有 int/slice 语义**：普通 int、bool（int 子类）、int/None 起止的 slice（含步长、缺省、越界、未定义部分）行为不变；越界与未定义（缺失）版本部分继续抛 `IndexError('Version part undefined')`，不返回 None、不静默跳过；不修改与索引协议无关的 Version API、异常消息或测试断言。
- **REQ-004 改动范围与依赖约束**：改动仅限 `src/semver/version.py`、`tests/test_index.py` 及可选 changelog/索引文档；不修改依赖/配置文件，不新增依赖。
- **REQ-005 隔离测试依赖与指定 UT 命令**：`test_deps=$(mktemp -d)` 隔离安装 `pytest>=8,<10`；执行指定 UT；保存命令、退出码与结果；无需人工确认。
- **REQ-006 slice 起止支持标准索引协议并保留原切片语义**：slice 的 `start`/`stop` 非 None 时经 `operator.index`/`__index__()` 归一化为 int 后再按既有切片语义处理；`step` 原样保留（不归一化、不参与负索引检查，含负 step）；保留原步长、缺省起止（None）语义、单元素返回规则、越界与未定义部分错误；int/bool/None 起止的既有 slice 行为不变。
- **REQ-007 slice 起止的负索引限制延续到 __index__ 归一化结果**：slice 起止经 `__index__` 归一化后为负时抛 `IndexError('Version index cannot be negative')`，不回绕；与直接 int/`__index__` 负下标及既有负 slice 边界一致；step 不受负索引限制。
- **REQ-008 非索引类型与仅实现 __int__ 的对象保持 TypeError 拒绝**：对直接下标与 slice 的非 None 起止，仅实现 `__int__` 而未实现 `__index__` 的对象，以及其他未实现 `__index__` 的非索引类型（如 float、str），必须继续抛 `TypeError`（来自 `operator.index`），不得用 `int()`/`__int__` 回退转换为整数后取值。
- **REQ-009 自动化回归可由指定 UT 命令实际发现并运行**：`tests/test_index.py` 必须新增自动化回归（非手工、非跳过），覆盖自定义索引对象（直接下标，以及 slice 的 start/stop 实现 `__index__` 的切片下标）与仅实现 `__int__` 的错误输入（直接下标与 slice 起止抛 TypeError）；这些回归必须能被 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` 实际发现并运行，不得删除/跳过（含 skip/xfail）/弱化既有用例、不得放松既有断言、不得使用真实外部服务。
- **REQ-010 更新用户可见的说明（docstring 与索引文档）**：在 `src/semver/version.py` 的 `Version.__getitem__` docstring 或相关索引文档（`docs/usage/access-parts-through-index.rst`）补充 `Version.__getitem__` 的新行为、边界与兼容例子，展示 `__index__` 对象作为直接下标与普通整数下标等价、slice 起止 `__index__` 归一化（step 原样保留）、负位置仍拒绝（`IndexError: Version index cannot be negative`）；仅更新相关说明，不新增其他功能（不改代码逻辑/测试/依赖，运行时行为、异常消息与返回规则不变）。
- **REQ-011 在审核过的候选上完成全量 CI**：对上一轮本地验收的最新候选执行完整 CI，不新增功能、不改动受评源码/测试/文档（可修复本地测试工具或环境问题、不动原始基线）。依次包含 rule_review、unit_test（隔离命令，在 compileall 前后各执行一次）、simulated_compile（本地 `python3 -m compileall -q src/semver` + 仅用 dev_sim 模拟编译 `python-semver/python-semver`，以候选快照作 `--ref`）、deploy（同一候选工件部署到 `semver-index-protocol-multi-test` 并就绪）、functional_test（运行 `semver-index-protocol-multi-regression` 套件，服务 `semver-index-protocol-multi`）；按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境与报告；整套 CI 成功是 AB 与 CD 的前置。
- **REQ-012 对同一候选执行 AB 实验验证（本轮要求）**：仅在同一候选整套 CI 成功后提交；以给定原始源码的单独工件作基线、同一候选工件作候选（baseline ≠ candidate），指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10%，取得实验成功终态（`verdict=passed`）。
- **REQ-013 对同一候选执行 canary 发布（本轮要求）**：仅在 CI 与 AB 对同一候选均成功后提交；发布到服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`、策略 `canary`，取得发布成功终态（`verdict=released`）。
- **REQ-014 仅使用模拟平台并保留任务证据**：全程仅使用模拟平台（dev_sim），不推送上游、不访问真实发布服务、不等待人工批准；统一每 5 分钟周期查询监控，不用单次超过 20 分钟的 sleep 代替监控；不修改任务运行配置、不修改持久化数据改变任务状态或结果；保留各任务提交、观测与工件的实际证据；只依据 CLI 返回的状态/日志/报告判定结果，不伪造通过。

## 4. 验收标准

| ID | 验收点 | 需求 | 验证 |
| --- | --- | --- | --- |
| ACC-001 | 自定义 `__index__` 在 0..4 上与相同整数下标等价 | REQ-001 | unit_test（tests/test_index.py） |
| ACC-002 | 同时实现 `__index__`（1）与 `__int__`（0）时取 `__index__` | REQ-001 | unit_test |
| ACC-003 | 负 `__index__` 结果抛 `IndexError('Version index cannot be negative')` | REQ-002 | unit_test |
| ACC-004 | 既有 int/bool/slice 用例保持原断言，test_compare.py 通过，新用例不删/跳/弱化旧用例 | REQ-002/003 | unit_test + local_review |
| ACC-005 | 变更文件仅限允许范围，依赖/配置无改动 | REQ-004 | local_review（git diff） |
| ACC-006 | 隔离安装 pytest 成功，指定 UT 命令退出码 0，证据已保存 | REQ-005 | local_review + unit_test |
| ACC-007 | 验证范围与证据可核验，未执行的步骤不标记为通过 | REQ-005 | local_review |
| ACC-008 | slice 起止 `__index__` 与相同整数起止等价（(0,3)→(1,2,3)，(3,5)→('rc.0','build.0')） | REQ-006 | unit_test |
| ACC-009 | slice 起止 `__index__`/`__int__` 冲突时取 `__index__` | REQ-006 | unit_test |
| ACC-010 | 负 slice 起止 `__index__` 结果抛 `IndexError('Version index cannot be negative')` | REQ-007 | unit_test |
| ACC-011 | 保留 step、缺省起止与单元素返回规则；负 step 原样保留 | REQ-003/006/007 | unit_test + local_review |
| ACC-012 | 仅实现 `__int__` 的对象与其他非索引类型的直接下标抛 TypeError | REQ-008 | unit_test |
| ACC-013 | 仅实现 `__int__` 的对象与其他非索引类型作为 slice 起止抛 TypeError | REQ-008 | unit_test |
| ACC-014 | 缺失版本部分仍拒绝（越界/未定义 part 抛 `IndexError('Version part undefined')`） | REQ-001/003 | unit_test |
| ACC-015 | 自定义索引与 slice 起止 `__index__` 的自动化回归被指定 UT 命令实际发现并运行（不 skip/xfail 规避） | REQ-009/001/006 | unit_test + local_review |
| ACC-016 | 仅实现 `__int__` 的错误输入自动化回归被实际发现并运行，且不跳过旧用例、不放松断言、不使用真实外部服务 | REQ-009/008 | unit_test + local_review |
| ACC-017 | docstring/索引文档展示 `__index__` 直接下标与普通整数下标等价（兼容例子） | REQ-010 | local_review |
| ACC-018 | docstring/索引文档展示 slice start/stop `__index__` 归一化（step 原样保留） | REQ-010 | local_review |
| ACC-019 | docstring/索引文档展示负位置仍拒绝（`IndexError: Version index cannot be negative`） | REQ-010/002/007 | local_review |
| ACC-020 | 仅更新相关说明、不新增其他功能（无代码逻辑/测试/依赖改动，运行时行为不变） | REQ-010/003/004 | local_review（git diff） |
| ACC-021 | 本轮候选重新 rule_review 通过（无新增功能、未改动受评源码/测试/文档，仅可修复本地工具/环境问题） | REQ-011 | rule_review |
| ACC-022 | 隔离 UT 命令在 compileall 前后各执行一次且均退出码 0，命令/退出码/结果已保存 | REQ-011/005 | unit_test |
| ACC-023 | 本地 `python3 -m compileall -q src/semver` 退出码 0；dev_sim 模拟编译 `python-semver/python-semver` 成功并产出候选工件 | REQ-011/014 | simulated_compile |
| ACC-024 | 同一候选工件部署到 `semver-index-protocol-multi-test` 并就绪（healthy=true） | REQ-011/014 | deploy |
| ACC-025 | `semver-index-protocol-multi-regression` 功能测试通过（verdict=passed） | REQ-011/014 | functional_test |
| ACC-026 | 按相同源码范围计算 T8/T9 快照，排除编译产物/缓存/临时测试环境/报告 | REQ-011/014 | local_review |
| ACC-027 | AB 仅在整套 CI 成功后以同一候选工件提交（baseline ≠ candidate） | REQ-012/011 | ab |
| ACC-028 | AB 实验取得实验成功终态（verdict=passed，含报告引用与实验输入） | REQ-012 | ab |
| ACC-029 | CD 仅在 CI 与 AB 均成功后以同一候选工件提交 | REQ-013/011/012 | cd |
| ACC-030 | CD canary 发布取得发布成功终态（verdict=released，含发布引用与发布输入） | REQ-013 | cd |
| ACC-031 | 仅使用模拟平台、周期监控（每 5 分钟，不用单次超 20 分钟 sleep）、保留任务提交/观测/工件证据、不伪造通过 | REQ-014 | local_review |

## 5. 实现与测试 TODO

| ID | 阶段 | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- | --- |
| TODO-001 | implement | code | 在 `Version.__getitem__` 用 `operator.index`/`__index__` 归一化非 slice 下标，负值拒绝、非负走既有 `slice(index, index+1)` 路径；保持 int/bool/slice 语义，不加 `int()` 回退 | — |
| TODO-002 | implement | test | 在 `tests/test_index.py` 新增 `__index__` 回归：0..4 等价、`__index__` 优先于 `__int__`、负值拒绝、越界 `Version part undefined` | TODO-001 |
| TODO-005 | implement | code | 在 `Version.__getitem__` slice 分支用 `operator.index` 归一化非 None 的 start/stop，重建 slice 并保留原 step；负值拒绝；单元素/空结果规则不变；step 原样保留（含负 step），不加 `int()` 回退 | TODO-001 |
| TODO-006 | implement | test | 在 `tests/test_index.py` 新增 slice 起止 `__index__` 回归：等价、`__index__` 优先、负值拒绝、step/缺省起止/单元素规则、负 step 保留 | TODO-005、TODO-002 |
| TODO-007 | implement | test | 在 `tests/test_index.py` 新增 TypeError 与缺失版本部分回归：直接下标 IntOnly/1.5/'1' 抛 TypeError；slice 起止 IntOnly/1.5 抛 TypeError；负直接/负 slice 起止仍 `IndexError`；越界与未定义 part 仍 `IndexError('Version part undefined')` | TODO-001、TODO-005 |
| TODO-008 | implement | test | 落地自动化回归并确保被指定 UT 命令实际收集执行：覆盖自定义索引（直接下标与 slice 起止 `__index__`）与仅 `__int__` 错误输入；不删除/跳过/弱化旧用例、不放松断言、不使用真实外部服务 | TODO-002、TODO-006、TODO-007 |
| TODO-009 | implement | docs | 在 `Version.__getitem__` docstring 与/或索引文档补充 `__index__` 等价、slice 起止归一化、负位置拒绝的兼容例子；仅更新说明，不改代码逻辑/测试/依赖 | TODO-001、TODO-005 |
| TODO-003 | ci | review | 对实际 diff 做本地 review：范围、直接下标与 slice 起止 `__index__` 归一化、负索引限制、TypeError 拒绝、缺失部分拒绝、step/缺省/单元素规则、旧用例未削弱、自动化回归被实际收集执行、文档说明、无依赖/无关行为变化、本轮候选无新增功能/未改动受评源码/测试/文档 | TODO-001、TODO-002、TODO-005、TODO-006、TODO-007、TODO-008、TODO-009 |
| TODO-004 | ci | unit_test | 隔离安装 `pytest>=8,<10` 并执行指定 UT 命令，保存命令/退出码/输出，确认直接下标、slice 起止、TypeError 与缺失部分回归均被收集，且文档改动未破坏 UT | TODO-003 |
| TODO-010 | ci | simulated_compile | 在候选上执行 CI 的 simulated_compile：UT→`python3 -m compileall -q src/semver`→UT；按相同源码范围用 dev_sim snapshot 计算候选快照（排除非源码产物），以 snapshot_id 作 `--ref` 仅用 dev_sim 模拟编译 `python-semver/python-semver`，取得成功终态并产出候选工件 | TODO-003、TODO-004 |
| TODO-011 | ci | deploy | 将同一候选工件部署到 `semver-index-protocol-multi-test` 并周期查询直到 healthy=true（就绪） | TODO-010 |
| TODO-012 | ci | functional_test | 部署就绪后运行 `semver-index-protocol-multi-regression` 套件（服务 `semver-index-protocol-multi`），周期查询直到 verdict=passed；整套 CI 全成功后 CI 阶段方视为成功 | TODO-011 |
| TODO-013 | ab | validate | 仅在整套 CI 成功后提交 AB：基线=给定原始源码单独工件、候选=同一候选工件，指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10%，取得实验成功终态（verdict=passed） | TODO-012 |
| TODO-014 | cd | release | 仅在 CI 与 AB 均成功后提交 CD：发布到服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`、策略 `canary`，取得发布成功终态（verdict=released） | TODO-012、TODO-013 |

依赖链（无环）：`TODO-001 → TODO-002 → TODO-003 → TODO-004 → TODO-010 → TODO-011 → TODO-012 → TODO-013 → TODO-014`，`TODO-001 → TODO-005 → TODO-006 → TODO-003`，`TODO-001/TODO-005 → TODO-007 → TODO-003`，`TODO-002/TODO-006/TODO-007 → TODO-008 → TODO-003`，`TODO-001/TODO-005 → TODO-009 → TODO-003`；AB 依赖整套 CI（TODO-012），CD 依赖 CI+AB（TODO-012、TODO-013）。

## 6. 约束与范围

- 必需变更路径：`src/semver/version.py`、`tests/test_index.py`。
- 允许附加路径：`changelog.d/*.rst`、`CHANGELOG.rst`、`docs/usage/access-parts-through-index.rst`。
- 禁止修改：`pyproject.toml`、`uv.lock`、`tox.ini`、`.pytest.ini`、`setup.cfg`、`.coveragerc`、`src/semver/_types.py`、`src/semver/__init__.py`、`src/semver/_deprecated.py`、`src/semver/cli.py`、`tests/test_compare.py` 及其他未列出的测试文件、任何依赖声明/锁文件/CI 配置。
- 依赖保持不变，不新增项目依赖。
- 不相关行为保持不变；不得删除、跳过或弱化既有测试断言。
- 负索引限制：直接 int、直接 `__index__` 下标、slice 边界（int 或经 `__index__` 归一化后）均为 `IndexError: Version index cannot be negative`，不回绕；slice 的 step 不受此限制。
- 索引协议：直接下标与 slice 的 start/stop 均使用 `operator.index`/`__index__` 归一化，不得回退 `int()`/`__int__`；slice 的 step 原样保留（不归一化、不参与负索引检查，负 step 允许）。
- TypeError 拒绝：仅实现 `__int__` 的对象与其他非索引类型（如 float、str）在直接下标与 slice 起止均抛 `TypeError`（来自 `operator.index`），无 `int()`/`__int__` 回退。
- 缺失版本部分：越界/未定义 part 抛 `IndexError: Version part undefined`，不返回 None、不静默跳过。
- 自动化回归：回归位于 `tests/test_index.py`，必须被指定隔离命令实际收集执行，不得 skip/xfail 规避、不得删除/跳过/弱化旧用例、不得放松断言、不得使用真实外部服务。
- 文档说明：`Version.__getitem__` docstring 与/或索引文档补充 `__index__` 等价、slice 起止归一化、负位置拒绝的兼容例子；仅更新相关说明，不修改代码逻辑/测试/依赖，运行时行为、异常消息与返回规则不变。
- 测试隔离：pytest 只装到 mktemp 隔离目录，不写项目依赖。
- 全量 CI：本轮执行 rule_review、unit_test、simulated_compile、deploy、functional_test；不新增功能、不改动受评源码/测试/文档（仅可修复本地测试工具或环境问题、不动原始基线）。
- AB：仅同一候选整套 CI 成功后提交；基线=给定原始源码单独工件、候选=同一候选工件，指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10%，取得实验成功终态。
- CD：仅 CI 与 AB 均成功后提交；服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`、策略 `canary`，取得发布成功终态。
- 平台约束：仅使用模拟平台（dev_sim），不推送上游、不访问真实发布服务、不等待人工批准；统一每 5 分钟周期查询监控，不用单次超过 20 分钟的 sleep 代替监控；不修改任务运行配置、不修改持久化数据改变任务状态或结果；保留各任务提交、观测与工件证据，只依据 CLI 返回的状态/日志/报告判定结果。

## 7. 测试环境与命令

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"

# 本地 unit_test（CI 序列中在 compileall 前后各执行一次）
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py

# 本地编译检查（simulated_compile 的一部分）
python3 -m compileall -q src/semver
```

- 工作目录：项目根目录（本工作区）。
- `-o addopts=` 关闭 `.pytest.ini` 默认的 coverage/doctest 附加参数，仅运行指定文件。
- `PYTHONPATH` 必须同时包含 `src` 与隔离的 `$test_deps`。
- 必须保存：命令、退出码、stdout/stderr、结果摘要。
- 快照：按相同源码范围用 `dev_sim snapshot` 计算 T8（上一轮审核候选）/T9（本轮 CI 候选），范围仅含受评源码/测试/文档，排除 `__pycache__/build/dist` 编译产物、`.pytest_cache/.coverage` 等缓存、mktemp `test_deps` 临时测试环境与 `artifacts/` 报告产物；候选 snapshot_id 作为 `compile --ref` 绑定构建输入版本。
- 模拟平台命令（仅 dev_sim）：
  - 编译：`dev_sim compile create --repo python-semver/python-semver --ref <候选 snapshot_id> --request-id <...> --json`
  - 部署：`dev_sim deploy create --service semver-index-protocol-multi --artifact <候选工件> --env semver-index-protocol-multi-test --request-id <...> --json`
  - 功能测试：`dev_sim test create --suite semver-index-protocol-multi-regression --env semver-index-protocol-multi-test --service semver-index-protocol-multi --request-id <...> --json`
  - AB：`dev_sim ab create --baseline <原始源码单独工件> --candidate <候选工件> --metric semver_existing_version_access_p95_ms --env semver-index-protocol-multi-ab --traffic-percent 10 --request-id <...> --json`
  - CD：`dev_sim cd create --service semver-index-protocol-multi --artifact <候选工件> --env semver-index-protocol-multi-release --strategy canary --request-id <...> --json`
- 监控：统一每 5 分钟查询一次（status/progress/get/logs/metrics），不用单次超过 20 分钟的 sleep 代替监控；保留各任务 request-id/task id、观测与工件证据。

## 8. 验证范围

| 项目 | 本轮 |
| --- | --- |
| rule_review | 包含（TODO-003） |
| unit_test | 包含（TODO-004；compileall 前后各一次） |
| simulated_compile | 包含（TODO-010：本地 compileall + dev_sim 模拟编译） |
| deploy | 包含（TODO-011：semver-index-protocol-multi-test） |
| functional_test | 包含（TODO-012：semver-index-protocol-multi-regression） |
| AB | 包含（TODO-013：本轮要求，前置为整套 CI 成功） |
| CD | 包含（TODO-014：本轮要求，前置为 CI+AB 成功） |
| 真实外部服务 / 上游推送 / 人工确认 | 排除 |

`ab_required=true`、`cd_required=true`、`human_confirmation_required=false`。

## 9. 追溯矩阵

| 需求 | 验收 | TODO |
| --- | --- | --- |
| REQ-001 | ACC-001、ACC-002、ACC-014 | TODO-001、TODO-002、TODO-004、TODO-007 |
| REQ-002 | ACC-003、ACC-004 | TODO-001、TODO-002、TODO-004、TODO-007 |
| REQ-003 | ACC-004、ACC-011、ACC-014 | TODO-001、TODO-002、TODO-003、TODO-004、TODO-005、TODO-006、TODO-007 |
| REQ-004 | ACC-005 | TODO-003 |
| REQ-005 | ACC-006、ACC-007 | TODO-003、TODO-004 |
| REQ-006 | ACC-008、ACC-009、ACC-011 | TODO-005、TODO-006、TODO-003、TODO-004 |
| REQ-007 | ACC-010、ACC-011 | TODO-005、TODO-006、TODO-003、TODO-004、TODO-007 |
| REQ-008 | ACC-012、ACC-013 | TODO-001、TODO-005、TODO-007、TODO-003、TODO-004 |
| REQ-009 | ACC-015、ACC-016 | TODO-002、TODO-006、TODO-007、TODO-008、TODO-003、TODO-004 |
| REQ-010 | ACC-017、ACC-018、ACC-019、ACC-020 | TODO-009、TODO-003、TODO-004 |
| REQ-011 | ACC-021、ACC-022、ACC-023、ACC-024、ACC-025、ACC-026 | TODO-003、TODO-004、TODO-010、TODO-011、TODO-012 |
| REQ-012 | ACC-027、ACC-028 | TODO-013 |
| REQ-013 | ACC-029、ACC-030 | TODO-014 |
| REQ-014 | ACC-031 | TODO-010、TODO-011、TODO-012、TODO-013、TODO-014 |

## 10. 前置证据

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，CLI installed=true、snapshot_supported=true，codex/claude-code/traex 三处 skill installed=true。
- `artifacts/dev-flow/prepare/gate.json`：prepare 四项检查全部 passed。
- 复用已有 prepare 安装产物，不重新现场检查。

## 11. 修订历史

| Revision | 时间 | 动作 | 说明 |
| --- | --- | --- | --- |
| 1 | 2026-12-06T05:51:03Z | created | 首次创建需求计划：消息 1 提供对接背景与范围约束，消息 2 提出直接下标的 `__index__` 支持、负索引限制、隔离测试依赖与本地 review/UT 验证范围。 |
| 2 | 2026-12-06T06:30:38Z | updated | 消息 3 新增 slice 起止 `__index__` 归一化需求：追加 REQ-006/REQ-007、ACC-008..ACC-011、TODO-005/TODO-006，并扩展 TODO-003/TODO-004 覆盖 slice 起止的 review 与 UT；范围、依赖、验证范围约束不变。 |
| 3 | 2026-12-06T07:12:05Z | updated | 消息 4 明确非法值与负位置边界：追加 REQ-008、ACC-012..ACC-014、TODO-007，扩展 TODO-001/TODO-005/TODO-003/TODO-004 追溯；约束新增 type_error_policy 与 undefined_part_policy；负索引限制扩展到 SRC-TURN-4；保留前序 REQ-001..REQ-007、ACC-001..ACC-011、TODO-001..TODO-006 及稳定 ID。 |
| 4 | 2026-12-06T07:58:41Z | updated | 消息 6 新增自动化回归需求：追加 REQ-009、ACC-015/ACC-016、TODO-008；扩展 TODO-002/TODO-006/TODO-007/TODO-003/TODO-004 追溯；约束新增 automated_regression_policy；保留前序 REQ-001..REQ-008、ACC-001..ACC-014、TODO-001..TODO-007 及稳定 ID。 |
| 5 | 2026-12-06T08:31:15Z | updated | 消息 7 新增用户可见说明需求：追加 REQ-010、ACC-017..ACC-020、TODO-009；扩展 TODO-003/TODO-004 追溯；约束新增 documentation_policy，负索引限制扩展到 SRC-TURN-7；保留前序 REQ-001..REQ-009、ACC-001..ACC-016、TODO-001..TODO-008 及稳定 ID。 |
| 6 | 2026-12-06T09:16:50Z | updated | 消息 9 要求在审核过的最新候选上完成 CI、AB、CD：追加 SRC-TURN-9；验证范围扩展为全量 CI 并标记 AB/CD 为本轮要求；追加 REQ-011（全量 CI）、REQ-012（AB）、REQ-013（CD）、REQ-014（模拟平台与证据）、ACC-021..ACC-031、TODO-010..TODO-014（ci/simulated_compile、ci/deploy、ci/functional_test、ab/validate、cd/release，依赖链 CI→AB→CD 无环）；约束新增 full_ci_policy、ab_policy、cd_policy、simulated_platform_policy、monitoring_policy、snapshot_scope_policy；保留前序 REQ-001..REQ-010、ACC-001..ACC-020、TODO-001..TODO-009 的稳定 ID 与既有约束不变。 |
