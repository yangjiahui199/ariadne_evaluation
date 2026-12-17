# 需求与执行计划：修复并增强 stack_cols 横向拼接（无表头、不同宽度、列顺序与类型保持、不改输入、有表头及非法混合行为保持）并补充 stack_cols 文档说明，并对同一候选完成完整 CI、AB 与 CD 发布

- 计划 ID：`tablib-stack-cols-headerless`
- 业务根目录：项目根目录（workspace）
- 状态：修改原计划（plan_action=updated）
- 更新时间：2026-11-28T17:11:52Z

## 背景与缺陷定位

`src/tablib/core.py` 的 `Dataset.stack_cols`（769-813 行）对无表头场景处理有缺陷：

- `if self.headers or other.headers:` 在两者均为 `None` 时为假，不会抛 `HeadersNeeded`（符合预期：无表头应允许拼接）。
- 原实现 `new_headers = self.headers + other.headers` 在 `None + None` 时抛 `TypeError`，被捕获为 `None`。
- 随后 `for column in self.headers:` 对 `None` 迭代，抛 `TypeError: 'NoneType' object is not iterable`。

即：两个无表头且行数相同的 Dataset 经 `stack_cols` 拼接时，本应返回无表头、按数字列位置对齐的横向拼接结果，实际却崩溃，且实现未按数字列索引取值。

历次调整逐步锁定 `stack_cols` 语义：支持左、右表宽度不同、结果保持左侧各列原顺序与右侧各列原顺序、各列数据类型不变、不得就地修改左、右输入对象；明确**有表头及非法混合的既有行为保持**（双有表头沿用原有表头拼接、仅一侧带表头抛 `HeadersNeeded`、左右行数不匹配抛 `InvalidDimensions`、非 Dataset 抛 `TypeError`）；新增**自动化回归**（新增测试函数名含 `stack`、覆盖四类场景、不跳过/不放松/不使用真实外部服务）；并补充**用户可见文档说明**（docstring 或 HISTORY.md 三点内容+兼容例子）。

**本轮范围调整**：验证范围由「仅本地 review+UT，不执行编译/部署/功能测试/AB/CD」更新为**完整 CI/AB/CD**，且本轮无代码实现改动——不修改受评源码、测试或文档。保留既有 stack_cols 行为与范围保护约束。

## 有效需求

| ID | 需求 | 来源 |
| --- | --- | --- |
| REQ-1 | 两个 headers 为 None 且 height 相同的 Dataset 经 stack_cols 按行并排拼接后，结果仍无表头，列按数字列位置对齐（self 列在前、other 列在后） | user |
| REQ-2 | 无表头场景不得遍历空表头（None），按数字列索引取值，不做 None 迭代/拼接 | user |
| REQ-3 | 双有表头时沿用原有表头拼接逻辑：按各自列名取列，结果 headers 为 self.headers + other.headers，不得改变 | user |
| REQ-4 | 改动范围锁定：仅 src/tablib/core.py 的 stack_cols 及 docstring、tests/test_tablib.py 相关测试 | user |
| REQ-5 | 完整 CI 验证：重新 review + 依次执行三条本地命令（pytest→compileall→pytest，均记录命令/退出码/输出），范围覆盖 review/unit_test/compile/deploy/functional_test 五项 | user |
| REQ-6 | 支持左、右表宽度（列数）不同的横向拼接，结果宽度为两者之和；行数仍需相同 | user |
| REQ-7 | 结果保持左侧各列原顺序与右侧各列原顺序（左表各列后接右表各列） | user |
| REQ-8 | 各列数据类型保持不变，不做类型转换/字符串化 | user |
| REQ-9 | 不得就地修改左、右输入对象，返回新 Dataset 实例 | user |
| REQ-10 | 仅一侧带表头时继续抛 HeadersNeeded，不得改变 | user |
| REQ-11 | 左右行数不匹配时继续抛 InvalidDimensions，不得改变 | user |
| REQ-12 | 非 Dataset 入参继续抛 TypeError（由原 REQ-3 既有行为保持拆出，仍有效） | derived |
| REQ-13 | 为 stack_cols 增加自动化回归测试，能被既定 -k stack 命令实际发现运行；所有新增测试函数名含 stack，覆盖四类场景 | user |
| REQ-14 | 回归测试不跳过旧用例、不放松既有断言、不使用真实外部服务 | user |
| REQ-15 | 在 stack_cols docstring 或 HISTORY.md 补充新行为、边界与兼容例子，准确涵盖三点：双无表头按列索引拼接、仅一侧带表头抛 HeadersNeeded、行数不等抛 InvalidDimensions | user |
| REQ-16 | 文档改动仅更新 stack_cols 相关说明，不新增功能、不改变 stack_cols 实现、依赖与不相关行为不变 | user |
| REQ-17 | dev_sim 模拟编译（jazzband/tablib）取得成功 artifact；部署同一候选到 tablib-headerless-stack-multi-test 并就绪；运行 tablib-headerless-stack-multi-regression 套件（服务 tablib-headerless-stack-multi）取得 verdict=passed | user |
| REQ-18 | AB：仅在整套 CI 成功后提交，基线为给定原始源码单独工件，metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、流量 10%，取得实验成功终态 | user |
| REQ-19 | CD：仅在 CI 与 AB 对同一候选均成功后以 canary 发布到 tablib-headerless-stack-multi/tablib-headerless-stack-multi-release，取得成功终态 | user |
| REQ-20 | 本轮不新增功能、不改受评源码/测试/文档、不动原始基线；仅可修复本地测试工具或环境问题 | user |
| REQ-21 | 隔离测试依赖按 test_deps=$(mktemp -d)+pip install --target 准备；T8/T9 快照同源码范围计算并排除编译产物/缓存/临时测试环境/报告 | user |
| REQ-22 | 仅用模拟平台、不推送上游、不访问真实发布服务、不等待人工批准；周期查询（不用 >20min sleep）；保留各任务提交/观测/工件证据 | user |

## 验收点

| ID | 验收 | 映射需求 |
| --- | --- | --- |
| ACC-1 | 无表头同行数拼接后 headers is None，行结果等于 self 行 + other 行 | REQ-1 |
| ACC-2 | 不抛 `TypeError: 'NoneType' object is not iterable`，无对 None 的迭代/拼接 | REQ-2 |
| ACC-3 | 双有表头拼接后 headers 为 self.headers + other.headers，列按列名拼接，test_column_stacking 不回归 | REQ-3 |
| ACC-4 | diff 仅触及 core.py 的 stack_cols 及 docstring、test_tablib.py 相关测试 | REQ-4 |
| ACC-5 | CI 证据含三条本地命令完整记录（命令/退出码/输出）；范围覆盖 review/unit_test/compile/deploy/functional_test 五项 | REQ-5 |
| ACC-6 | 不同宽度无表头拼接后 headers is None、width 为两者之和；height 不等仍抛 InvalidDimensions | REQ-6 |
| ACC-7 | left=[(1,2),(3,4)]、right=[(5,6,7),(8,9,10)] 拼接后 result[0]==(1,2,5,6,7)、result[1]==(3,4,8,9,10) | REQ-7 |
| ACC-8 | 混合类型列（int/str）拼接后对应列元素类型一致，不被字符串化 | REQ-8 |
| ACC-9 | 调用前后 self/other 行数据、headers、width、height 不变；result 为新对象 | REQ-9 |
| ACC-10 | 仅一侧带表头（正反两向）抛 HeadersNeeded | REQ-10 |
| ACC-11 | 左右行数不同抛 InvalidDimensions | REQ-11 |
| ACC-12 | stack_cols('not a dataset') 抛 TypeError，test_stack_rejects_non_dataset 不回归 | REQ-12 |
| ACC-13 | 所有新增回归测试函数名含 stack，被 -k stack 实际收集运行；四类场景均有断言被执行 | REQ-13 |
| ACC-14 | -k stack 结果无 skipped/xfailed；既有断言未被删除/弱化；stack 相关用例无真实外部服务调用 | REQ-14 |
| ACC-15 | stack_cols 公开说明准确覆盖三点并含兼容例子，与实际实现（core.py 769-813 行）一致 | REQ-15 |
| ACC-16 | 文档 diff 仅触及 docstring 或 HISTORY.md 相关条目；stack_cols 函数体、依赖文件、不相关行为无功能性改动 | REQ-16 |
| ACC-17 | dev_sim compile 返回 artifact；deploy healthy=true；functional_test verdict=passed；均有 request-id/task-id/原始响应证据 | REQ-17 |
| ACC-18 | AB 仅整个 CI 成功后提交；baseline/candidate 不同；metric/env/traffic 正确；verdict=passed 且有原始报告 | REQ-18 |
| ACC-19 | CD 仅 CI+AB 同一候选成功后提交；canary/service/env 正确；verdict=released 且有原始报告 | REQ-19 |
| ACC-20 | 本轮无受评源码/测试/文档改动、未动基线；仅存在本地测试工具或环境修复 | REQ-20 |
| ACC-21 | 隔离依赖按指定命令安装、不改依赖文件；T8/T9 快照同范围计算并排除产物/缓存/临时环境/报告 | REQ-21 |
| ACC-22 | 仅模拟平台、周期查询（无 >20min sleep）、保留提交/观测/工件证据 | REQ-22 |

## 实现 TODO

| ID | 类型 | 说明 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | 修改 core.py 的 stack_cols：无表头分支按 range(width) 列索引 append_col，结果保持无表头；支持左右表不同宽度、列顺序为左表后接右表、类型不变、不修改输入；保留双有表头沿用原表头拼接、仅一侧带表头抛 HeadersNeeded、height 不等抛 InvalidDimensions、非 Dataset 抛 TypeError | — |
| TODO-2 | test | tests/test_tablib.py 新增/扩展无表头 stack_cols 测试（不同宽度、列顺序、类型不变、不修改输入）；新增/扩展双有表头拼接、仅一侧带表头抛 HeadersNeeded（正反两向）、height 不等抛 InvalidDimensions；所有新增测试函数名含 stack 以被 -k stack 选中，覆盖四类场景；不跳过旧用例、不放松既有断言、不使用真实外部服务 | TODO-1 |
| TODO-3 | verify（完整 CI） | 重新 review（范围/无新增功能/不改受评文件/不动基线）+ 隔离安装测试依赖 + 依次执行三条本地命令（pytest→compileall→pytest，均记录命令/退出码/输出）+ dev_sim compile(jazzband/tablib, ref=候选 source_snapshot) + deploy(tablib-headerless-stack-multi-test 就绪) + functional_test(tablib-headerless-stack-multi-regression, verdict=passed)；仅模拟平台、周期查询、保留证据 | TODO-1, TODO-2, TODO-4 |
| TODO-4 | implement（文档） | 在 core.py 的 stack_cols docstring 或 HISTORY.md 补充新行为、边界与兼容例子，准确覆盖三点；只更新说明，不改实现 | TODO-1 |
| TODO-5 | verify（AB） | 整套 CI 成功后提交：baseline=给定原始源码单独工件、candidate=当前 CI 工件，metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、流量 10%，取得 verdict=passed 成功终态 | TODO-3 |
| TODO-6 | verify（CD） | CI 与 AB 对同一候选均成功后提交：canary 策略发布到 tablib-headerless-stack-multi/tablib-headerless-stack-multi-release，取得 verdict=released 成功终态 | TODO-3, TODO-5 |

## 依赖与环境

- 测试运行时依赖（隔离安装，不改项目依赖文件）：`pytest>=8,<10`、`xlrd`、`odfpy`、`openpyxl`。
- 隔离安装：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`。
- 本地 CI 命令序列（三条均记录命令/退出码/输出）：
  1. `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
  2. `python3 -m compileall -q src/tablib`
  3. `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 模拟平台任务（dev_sim，仅本地模拟）：
  - compile：`repo=jazzband/tablib`、`ref=<候选 source_snapshot>`、`target=default`。
  - deploy：`service=tablib-headerless-stack-multi`、`env=tablib-headerless-stack-multi-test`、`artifact=<compile artifact>`。
  - functional_test：`suite=tablib-headerless-stack-multi-regression`、`service=tablib-headerless-stack-multi`、`env=tablib-headerless-stack-multi-test`。
  - ab：`baseline=<给定原始源码单独工件>`、`candidate=<CI artifact>`、`metric=tablib_captioned_stack_p95_ms`、`env=tablib-headerless-stack-multi-ab`、`traffic_percent=10`。
  - cd：`service=tablib-headerless-stack-multi`、`env=tablib-headerless-stack-multi-release`、`strategy=canary`。

## 约束

1. 仅允许修改 `src/tablib/core.py`（stack_cols 及 docstring）、`tests/test_tablib.py`（stack/stack_cols 相关测试）与 `HISTORY.md`（stack_cols 相关条目，仅本轮文档说明）。
2. 依赖项不变：不改 `pyproject.toml`、`tox.ini`、`tests/requirements.txt`、`docs/requirements.txt`。
3. 不相关行为不变：仅修复/增强 stack_cols 横向拼接路径与补充其文档说明，不改 stack、transpose、append_col、get_col 等其他方法语义。
4. 后续验证执行完整 CI（review、unit_test、compile、deploy、functional_test 五项，同一候选），并在整套 CI 成功后按序执行 AB 与 CD；AB 依赖整套 CI 成功，CD 依赖 CI 与 AB 对同一候选均成功。
5. 回归测试不跳过旧用例、不放松既有断言、不使用真实外部服务；新增测试函数名含 stack 以被 -k stack 选中。
6. 文档改动仅限 stack_cols docstring 或 HISTORY.md 相关条目；不新增功能、不改 stack_cols 实现与不相关行为。
7. 本轮不新增功能、不修改受评源码/测试/文档、不动原始基线；仅可修复本地测试工具或环境问题，且修复不落在受评源码/测试/文档范围内。
8. 隔离测试依赖按 `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" ...` 准备；source/test 快照（T8/T9）按相同源码范围计算，排除编译产物（__pycache__）、缓存、临时测试环境（test_deps）与报告文件。
9. 只使用模拟平台（dev_sim），不推送上游、不访问真实发布服务、不等待人工批准；周期查询各任务进度（不用单次超过 20 分钟的 sleep 代替监控）；保留各任务提交、观测与工件的实际证据。

## 受保护路径

- 允许（历史实现边界）：`src/tablib/core.py`、`tests/test_tablib.py`、`HISTORY.md`。
- 禁止示例：`pyproject.toml`、`tox.ini`、`tests/requirements.txt`、`docs/`、`.github/`、`src/tablib/formats/`、`src/tablib/packages/`。
- 注意：本轮为验证与发布阶段，不再对受评源码/测试/文档做任何改动（见约束 7）；上述 allowlist 不构成本轮继续修改这些文件的授权。

## 门禁结论

五项门禁全部通过：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。详见 `gate.json`。
