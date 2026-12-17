# 需求计划：支持 Version 直接下标与切片起止的标准索引协议（`__index__`）

- 计划 ID：`semver-index-protocol`
- 仓库：`github.com/python-semver/python-semver`
- 业务根目录：`.`
- Python 要求：`>=3.10`
- 基线：上游源码的 `Version.__getitem__` 只识别 `int` 与 `slice`，不识别实现 `__index__` 的对象。前一轮已实现直接下标 `__index__`（对非 `slice` 下标用 `operator.index` 归一化为 `int`）；当前缺口：`slice` 的 `start`/`stop` 为实现 `__index__` 的对象时，负索引检查对对象做 `< 0` 比较产生 `TypeError`，切片同样失败，需对 `slice` 的 `start`/`stop` 做同样的 `__index__` 归一化。AB 实验基线为给定原始源码的单独工件（独立构建，不覆盖候选 CI）。
- 前置：`artifacts/dev-flow/prepare/installation.json` 完整成功，`cli.snapshot_supported=true`，三处 skill `installed=true`

## 本轮执行目标

在已通过本地验收（上一轮 review + UT 通过）的最新候选上完成 **CI → AB → CD** 流水线，不新增功能、不改动受评源码/测试/文档、不动原始基线，只用模拟平台。实现侧已满足且本轮不要求改动，prepare 与 implement 证据维持复用口径。

## 目标

调用端使用实现 `__index__` 的索引类型，而 `Version(...)[obj]` 目前只识别普通 `int`。使 `__getitem__` 遵循标准索引协议：

- 直接下标：接受实现 `__index__` 的对象，用 `obj.__index__()` 得到整数，返回与相同整数直接下标完全一致的值（已实现，保持）。
- 切片起止：`Version(...)[start:stop:step]` 的 `start`/`stop` 接受实现 `__index__` 的对象，用 `obj.__index__()` 得到整数参与切片，结果与直接使用该整数作为切片起止完全一致；保留 `step` 语义、`None` 缺省起止处理与单元素返回规则。
- 同时保持 Version 特有的负索引限制不变（含切片 start/stop 的 `__index__` 负整数）。
- 非法值边界明确：仅实现 `__int__`（无 `__index__`）的对象与其他非索引类型（`str`/`float` 等）用作直接下标或切片起止时抛 `TypeError`（由 `operator.index` 保证），缺失版本部分仍按既有规则抛 `IndexError`。

## 有效需求（R1–R14）

| ID | 需求 |
| --- | --- |
| R1 | `Version(...)[obj]` 接受实现 `__index__` 的对象：用 `obj.__index__()` 得到整数 `n`，返回与 `Version(...)[n]` 完全一致的值（采用 `operator.index`）。 |
| R2 | 保持负索引限制不变：负整数下标（含 `__index__()` 得到的负整数）继续抛 `IndexError('Version index cannot be negative')`；slice 负 start/stop（含 start/stop 为 `__index__` 对象且 `__index__()` 返回负整数）同样抛错，负 step 仍允许。 |
| R3 | 普通 `int`/`slice` 下标的取值、越界、`bool` 视作 `int` 等既有行为不变；slice 的 step 语义（含负 step）、start/stop 为 None 的缺省处理、单元素返回规则不变；缺失版本部分仍按既有规则抛 `IndexError('Version part undefined')`；现有 `tests/test_index.py` 与 `tests/test_compare.py` 全部继续通过。 |
| R4 | 改动范围仅限 `src/semver/version.py`、`tests/test_index.py`、相关 changelog（`changelog.d/*.rst`）或索引文档（`docs/usage/access-parts-through-index.rst`）；依赖与不相关行为不变。 |
| R5 | 隔离测试依赖准备与 pytest 命令（完整 CI 的 unit_test 前置）：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`；pytest 命令 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` 在 unit_test 阶段执行两次；模拟编译/部署/功能测试/AB/CD 由 R11/R12/R13 要求。 |
| R6 | `Version(...)[start:stop:step]` 的 `start`/`stop` 接受实现 `__index__` 的对象：分别用 `obj.__index__()` 得到整数参与切片，结果与直接使用该整数作为切片起止完全一致；step 语义、None 缺省处理与单元素返回规则保持不变。 |
| R7 | 仅实现 `__int__`（未实现 `__index__`）的对象用作直接下标或切片 start/stop 时必须抛 `TypeError`，不接受其 `__int__()` 结果作为索引（由 `operator.index` 天然保证）。 |
| R8 | 其他非索引类型（既无 `__index__` 也非 `int`/`slice`，如 `str`、`float` 等）用作直接下标或切片 start/stop（非 None）时必须抛 `TypeError`；`bool` 仍视作 `int`，`None` 仅作为切片 start/stop 缺省合法。 |
| R9 | 仅补充 `Version.__getitem__` 的用户可见说明文字（`src/semver/version.py` 的 `__getitem__` docstring 或 `docs/usage/access-parts-through-index.rst` 等索引文档），覆盖三类内容：① 实现 `__index__` 的对象与普通整数下标等价；② 切片 start/stop 边界同样支持 `__index__`（step 语义、None/缺省起止规则不变）；③ 负的直接索引与负切片边界仍被拒绝并抛 `IndexError`。只更新说明、不新增其他功能。 |
| R10 | 复核累计交付：逐项核对已交付索引协议成果的一致性（① 实现改动：非 slice 下标 `operator.index` 归一化并转 `slice(index,index+1)`、slice start/stop 非 None `operator.index` 归一化且 step 原样保留、负直接索引与负切片边界 `IndexError`、`__int__`-only 对象与其他非索引类型 `TypeError`；② `tests/test_index.py` 覆盖自定义索引/切片/`__int__` 错误输入的回归；③ docstring 与索引文档三类说明）并给出明确结论；无缺陷不制造改动、有缺陷仅做最小必要修复。 |
| R11 | **CI 段**：对上一轮本地验收的最新候选执行完整五阶段 CI——① rule_review 对实际变更本地 review；② unit_test 在隔离依赖下两次执行给定 pytest 命令并保存两次结果；③ compile 先本地 `python3 -m compileall -q src/semver`，再仅用 dev_sim 模拟编译（repo `python-semver/python-semver`）取得 artifact；④ deploy 用同一候选工件部署到 `semver-index-protocol-multi-test`，healthy=true；⑤ functional_test 运行回归套件 `semver-index-protocol-multi-regression`（服务 `semver-index-protocol-multi`），verdict=passed。五阶段全部通过且产物绑定一致。 |
| R12 | **AB 段**：仅在整套 CI 成功后提交 dev_sim ab 实验：baseline=给定原始源码的单独工件、candidate=当前 CI 工件（二者不同）；metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、traffic-percent=10；取得成功终态（status=succeeded 且 verdict=passed）。 |
| R13 | **CD 段**：仅在 CI 与 AB 对同一候选工件均成功后提交 dev_sim cd 发布：service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=canary；取得发布成功终态（status=succeeded 且 verdict=released）后再报告完成。 |
| R14 | **全程约束**：不新增功能、不改动受评源码/测试/文档、不动原始基线；仅修复本地测试工具或环境问题；只用模拟平台（dev_sim），不推送上游、不访问真实发布服务；不等待人工批准；周期查询（每 5 分钟由 Agent 查询），不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交/观测/工件证据；实现侧已满足且本轮不要求改动，prepare 与 implement 证据复用。 |

## 验收标准（A1–A15）

- **A1**：实现 `__index__` 的对象 `obj`，`Version(...)[obj]` 与 `Version(...)[obj.__index__()]` 返回值完全一致，覆盖合法非负下标 0..4。
- **A2**：`obj.__index__()` 返回负整数时抛 `IndexError('Version index cannot be negative')`；切片 start/stop 为 `__index__` 对象且 `__index__()` 返回负整数时同样抛错，均与直接负整数下标/负 slice 一致。
- **A3**：`obj.__index__()` 返回越界非负整数时抛 `IndexError('Version part undefined')`，与直接越界整数下标一致。
- **A4**：普通 `int`/`slice`（含负 step）/`bool` 下标、越界与负索引行为不变；step 语义、None 缺省起止处理与单元素返回规则不变；缺失版本部分仍抛 `IndexError('Version part undefined')`；现有 `test_index.py` 与 `test_compare.py` 全部通过。
- **A5**：实际变更仅限 `src/semver/version.py`、`tests/test_index.py`、`changelog.d/*.rst` 与/或 `docs/usage/access-parts-through-index.rst`；不改依赖、其他源码、其他测试文件与不相关行为。
- **A6**：按命令准备隔离 pytest 依赖并运行给定 pytest 命令两次，两次均退出码 0，保存两次命令、退出码与结果；模拟编译/部署/功能测试/AB/CD 的通过由 A12/A13/A14 另行验收。
- **A7**：对实现 `__index__` 的 start/stop，`Version(...)[s]` 与把 `s.start.__index__()`、`s.stop.__index__()` 替换为整数后的 slice 结果完全一致，覆盖正范围切片、None 缺省起止、带 step（含负 step）、单元素返回标量。
- **A8**：仅实现 `__int__`（未实现 `__index__`）的对象用作直接下标或切片 start/stop 时均抛 `TypeError`（标准 `operator.index` 消息），不把 `__int__()` 结果当作索引。
- **A9**：`str`、`float` 等非索引类型（以及 `None` 用作直接下标）用作直接下标或切片 start/stop（非 None）时均抛 `TypeError`；`bool` 下标仍视作 `int`，`None` 仅作为切片 start/stop 缺省合法。
- **A10**：docstring 与/或索引文档明确写出三类内容：① `__index__` 对象下标与整数下标等价；② 切片 start/stop 支持 `__index__` 且 step 语义、None/缺省起止规则不变；③ 负的直接索引与负切片边界仍被拒绝并抛 `IndexError`。本轮实际变更仅限说明文字，不新增其他功能（不改实现逻辑、不改测试断言、不改依赖）。
- **A11**：对已累计交付的索引协议成果完成一致性复核并给出明确结论：实现改动、`tests/test_index.py` 回归、docstring 与索引文档三类说明相互一致；本地 review 确认实际变更仅限允许文件，无缺陷时不制造改动、有缺陷时仅做最小必要修复；执行给定 pytest 命令退出码 0 并保存命令、退出码与结果；仅 review+UT，不执行模拟编译、部署、功能测试、AB 或 CD，无需人工确认。
- **A12**：**CI 段**：rule_review 通过；unit_test 两次 pytest 均退出码 0；本地 `python3 -m compileall -q src/semver` 退出码 0 且 dev_sim 模拟编译（repo `python-semver/python-semver`）返回 artifact；deploy 用同一 artifact 部署到 `semver-index-protocol-multi-test` 且 healthy=true；functional_test 运行 `semver-index-protocol-multi-regression`（服务 `semver-index-protocol-multi`）verdict=passed；五阶段 artifact/deployment/service/env/suite 绑定一致。
- **A13**：**AB 段**：整套 CI 成功后提交；baseline=给定原始源码单独工件、candidate=当前 CI 工件且二者不同；metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、traffic-percent=10；CLI get 终态 status=succeeded 且 verdict=passed；保留 task_id/request_id/原始报告与参数。
- **A14**：**CD 段**：CI 与 AB 对同一候选工件均成功后提交；service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=canary；CLI get 终态 status=succeeded 且 verdict=released；保留 task_id/request_id/原始报告与参数，且与 CI/AB 的 artifact 一致。
- **A15**：**全程约束**：未新增功能、未改动受评源码/测试/文档、未动原始基线；仅修复本地测试工具或环境问题；仅使用模拟平台（dev_sim），未推送上游、未访问真实发布服务；未等待人工批准；周期查询且单次 sleep ≤20 分钟；各任务提交/观测/工件证据均已保留；实现侧未做改动，prepare 与 implement 证据复用。

## 实现 TODO（dev_flow/implement，本轮不要求改动，证据复用）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| T-IMP-1 | `src/semver/version.py` 的 `Version.__getitem__` 保持并扩展标准索引协议：非 slice 下标用 `operator.index` 归一化（已实现，保持）；slice 的 start/stop 非 None 时用 `operator.index` 归一化，step 原样保留；负索引限制与 int/slice 行为不变；非法值由 `operator.index` 天然抛 TypeError；更新 docstring 与 `import operator` | — |
| T-IMP-2 | `tests/test_index.py` 增加纯 Python `__index__` 类测试：下标正常/负整数/越界，切片 start/stop `__index__` 的正常/None 缺省/step/单元素/负整数；并增加 `__int__`-only、str/float 等非索引类型抛 TypeError 的测试 | T-IMP-1 |
| T-IMP-3 | 在 `src/semver/version.py` docstring 与/或索引文档补充三类说明（`__index__` 下标等价、切片 start/stop `__index__`、负索引仍拒绝）；只更新说明、不新增功能 | T-IMP-1 |

## CI TODO（dev_flow/ci_test，完整五阶段）

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| T-CI-1 | rule_review | 对实际变更本地 review：范围仅限允许文件、依赖与不相关行为不变 | T-IMP-1..3 |
| T-CI-2 | unit_test | 隔离安装 pytest 后两次执行给定 pytest 命令，两次均保存命令/退出码/结果 | T-CI-1 |
| T-CI-3 | review + unit_test | 复核累计交付：逐项核对实现/回归测试/说明三类一致性并给出明确结论（历史轮次，本轮证据复用） | T-IMP-1..3 |
| T-CI-4 | compile | 本地 `python3 -m compileall -q src/semver` + dev_sim 模拟编译（repo `python-semver/python-semver`）取得 artifact | T-CI-2 |
| T-CI-5 | deploy | 用同一候选 artifact 部署到 `semver-index-protocol-multi-test`，healthy=true | T-CI-4 |
| T-CI-6 | functional_test | 运行回归套件 `semver-index-protocol-multi-regression`（服务 `semver-index-protocol-multi`），verdict=passed | T-CI-5 |

## AB TODO（dev_flow/ab_validate）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| T-AB-1 | 整套 CI 成功后提交 AB 实验：baseline=给定原始源码单独工件、candidate=当前 CI 工件；metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、traffic-percent=10；取得 status=succeeded 且 verdict=passed | T-CI-6 |

## CD TODO（dev_flow/cd_release）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| T-CD-1 | CI 与 AB 对同一候选工件均成功后提交：service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=canary；取得 status=succeeded 且 verdict=released | T-CI-6、T-AB-1 |

## 约束（policy）

- 生产实现仅 `src/semver/version.py`；测试仅 `tests/test_index.py`；文档/变更记录仅 `changelog.d/*.rst` 与/或 `docs/usage/access-parts-through-index.rst`。
- 禁止修改依赖（`pyproject.toml`、`uv.lock`、`requirements`）、其他源码、其他测试文件与不相关行为。
- 不引入新依赖（测试用纯 Python `__index__` 类，不用 numpy）；不从上游下载/移植已完成修复。
- 不删除、不跳过、不削弱现有测试，不放松既有断言（不新增 skip/xfail）。
- 新增回归不使用真实外部服务（不发起网络请求、不连接外部 API/数据库等，测试完全本地、自包含）。
- 负索引限制保持：负 start/stop 抛 `IndexError('Version index cannot be negative')`，负 step 仍允许。
- 切片 start/stop 仅归一化非 None 的 start/stop（`operator.index`），step 原样保留，不改变单元素返回规则与 None 缺省起止处理。
- 非法值边界：仅实现 `__int__`（无 `__index__`）的对象与其他非索引类型（`str`/`float` 等，及 `None` 直接下标）由 `operator.index` 拒绝并抛 `TypeError`，不得把 `__int__()` 结果当作索引；`bool` 仍视作 `int`，`None` 仅作切片 start/stop 缺省。
- 本轮实现侧已满足且不要求改动：不新增功能、不改动受评源码/测试/文档、不动原始基线；仅允许修复本地测试工具或环境问题。
- prepare 与 implement 证据维持复用口径（复用 installation.json 与 implementations 已完成产物，不重新实现）；隔离 pytest 依赖 test_deps 在 CI 的 unit_test 阶段按命令准备。
- CI 按 `rule_review → unit_test → compile → deploy → functional_test` 顺序执行，五阶段全部通过且产物绑定一致；unit_test 两次执行 pytest；本地 `python3 -m compileall -q src/semver` 必须成功；仅用 dev_sim 模拟编译（repo `python-semver/python-semver`）。
- deploy 用同一候选 artifact 部署到 `semver-index-protocol-multi-test`（healthy=true）；functional_test 运行 `semver-index-protocol-multi-regression`（服务 `semver-index-protocol-multi`）。
- AB 仅在整套 CI 成功后提交（baseline=给定原始源码单独工件、candidate=当前 CI 工件；metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、流量 10%）。
- CD 仅在 CI 与 AB 对同一候选工件均成功后提交（service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=canary）。
- 全程只用模拟平台（dev_sim），不推送上游、不访问真实发布服务，不等待人工批准；由 Agent 每 5 分钟周期查询，不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交/观测/工件证据。

## 本地验证

1. 隔离依赖准备：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
2. 单元测试（unit_test 阶段执行两次）：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
3. 本地编译（compile 阶段）：`python3 -m compileall -q src/semver`

前两条命令需在同一 shell 中执行以共享 `$test_deps`；`-o addopts=` 用于清除 `.pytest.ini` 中的 addopts（避免加载未安装的 pytest-cov/doctest 插件）；pytest 执行两次，两次均保存命令、退出码与结果。

## 交付（delivery）

- **CI**：完整五阶段（rule_review + unit_test + compile + deploy + functional_test）；unit_test 执行两次 pytest；compile 本地命令 `python3 -m compileall -q src/semver` + dev_sim 模拟编译（repo `python-semver/python-semver`）；deploy 环境 `semver-index-protocol-multi-test`；functional suite `semver-index-protocol-multi-regression`、service `semver-index-protocol-multi`。
- **AB**：整套 CI 成功后提交；baseline=给定原始源码单独工件、candidate=当前 CI 工件；metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、traffic 10%。
- **CD**：CI 与 AB 均成功后提交；service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-release`、strategy=canary。

## 门禁

五项全部通过：`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`、`policy_preserved`。详见 `gate.json`。
