# 需求计划：tablib 无表头 stack_cols 按列位置并排拼接

- 计划 ID：`tablib-headerless-stack-cols`
- 状态：已更新（`updated`）
- 业务根目录：`.`（tablib 仓库根）

## 目标

两个无表头（`headers is None`）且同行数（`height` 相等）的 `Dataset` 调用 `stack_cols`
后，按行并排拼接（列依次追加），结果仍保持无表头。实现必须按数字列位置（列索引）拼接，
不得遍历 `None`/空表头；允许左右表宽度不同；结果中左右两侧各自保持原始列顺序与数据类型；
实现不得就地修改左右输入对象。同时固化既有行为：双侧都有表头时沿用原有表头拼接逻辑，
仅一侧有表头继续抛 `HeadersNeeded`，行数不匹配继续抛 `InvalidDimensions`。新增可由
`-k stack` 发现并运行的自动化回归，覆盖双无表头拼接、多列顺序保持、输入不可变、不兼容输入
四类场景；测试名必须包含 `stack`；不跳过旧用例、不放宽断言、不使用真实外部服务。

补充 `stack_cols` 的用户可见说明（优先 `src/tablib/core.py` 的 `stack_cols` docstring，或
`HISTORY.md`），涵盖新行为、边界与兼容例子：双无表头按列索引并排拼接、有表头与无表头混用
仍抛 `HeadersNeeded`、输入行数需一致否则抛 `InvalidDimensions`。只更新相关说明、不新增功能。

最新请求将验证范围由「仅本地 review + 隔离依赖 `pytest -k stack`」扩展为完整 CI + AB + CD：
同一候选在本地 review 与 UT 通过后，执行本地 `python3 -m compileall -q src/tablib` 与
`dev_sim` 模拟编译（`jazzband/tablib`），将编译成功工件部署到 `service=tablib-headerless-stack-multi`、
`env=tablib-headerless-stack-multi-test`，就绪后运行功能套件 `tablib-headerless-stack-multi-regression`
（`service=tablib-headerless-stack-multi`）；CI 全部通过后执行 AB 实验（指标
`tablib_captioned_stack_p95_ms`、环境 `tablib-headerless-stack-multi-ab`、流量 10%、以给定原始
源码的单独工件作基线）；CI 与 AB 均通过后以 `canary` 策略发布到
`service=tablib-headerless-stack-multi`、`env=tablib-headerless-stack-multi-release`。仅使用模拟平台，
不访问真实发布服务。

## 有效需求

| ID | 需求 | 说明 |
| --- | --- | --- |
| REQ-1 | 无表头按列位置并排拼接 | 无表头、同 height 的两个 Dataset 用 `stack_cols` 拼接，结果仍无表头。 |
| REQ-2 | 不遍历 None/空表头 | 按数字列位置拼接，不得在 `headers is None` 时迭代 `self.headers`/`other.headers`。 |
| REQ-3 | 保留既有行为 | 双侧有表头沿用原有表头拼接、单侧有表头抛 HeadersNeeded、行数不匹配抛 InvalidDimensions、非 Dataset 抛 TypeError；依赖与不相关行为不变。 |
| REQ-4 | 改动范围限定 | 仅改 `src/tablib/core.py` 的 `stack_cols`（方法体 + docstring）、`HISTORY.md` 的 stack_cols 相关说明与 `tests/test_tablib.py` 相关测试/说明；不改依赖/配置、不新增功能。 |
| REQ-5 | 本地验证范围 | 本地验证为规则 review + 隔离依赖 `pytest -k stack`，保存命令/退出码/结果；原边界『不执行模拟编译/部署/功能测试/AB/CD』已由 REQ-12..14 的最新用户请求扩展取代。 |
| REQ-6 | 允许左右表宽度不同 | 左右宽度可不同，结果宽度相加，逐行左行 + 右行，短侧不截断、不填充。 |
| REQ-7 | 保持列顺序与数据类型 | 左右两侧各自保持原始列顺序，单元格值保持原始数据类型，不字符串化/转换。 |
| REQ-8 | 不得就地修改输入 | `stack_cols` 不改就地改 `self`/`other`，调用前后两表 headers/height/width/行内容/类型不变。 |
| REQ-9 | 四类场景自动化回归可被 `-k stack` 发现运行 | 新增回归覆盖双无表头拼接、多列顺序保持、输入不可变、不兼容输入四类场景；测试名必须包含 `stack`。 |
| REQ-10 | 回归测试完整性约束 | 不跳过旧用例、不放宽断言、不使用真实外部服务。 |
| REQ-11 | 补充用户可见说明 | 在 docstring（优先）或 HISTORY.md 说明双无表头按列索引拼接、混用仍抛 HeadersNeeded、行数需一致否则抛 InvalidDimensions 及兼容例子；只更新说明、不新增功能。 |
| REQ-12 | 验证范围扩展为完整 CI（compile/deploy/functional_test） | 本地 review + UT 后，同一候选执行本地 `python3 -m compileall -q src/tablib`、dev_sim 模拟编译（jazzband/tablib）、部署（service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-test）、功能测试（suite=tablib-headerless-stack-multi-regression）；取代 REQ-5 旧边界。 |
| REQ-13 | AB 验证（候选 vs 原始基线） | 整套 CI 通过后，以给定原始源码单独工件作基线、CI 成功工件作候选，指标 `tablib_captioned_stack_p95_ms`、环境 `tablib-headerless-stack-multi-ab`、流量 10%，取得实验成功终态。 |
| REQ-14 | CD 发布（canary） | CI 与 AB 对同一候选工件均通过后，以 `canary` 策略发布到 service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-release，取得发布成功终态。 |

## 验收点

| ID | 需求 | 验收标准 |
| --- | --- | --- |
| ACC-1 | REQ-1 | 无表头同 height 拼接：`result.headers is None`、`height` 不变、`width` 相加、逐行 `A[i] + B[i]`。 |
| ACC-2 | REQ-2 | 实现用列索引（`range(width)`/`get_col`）拼接，无表头分支不迭代 None。 |
| ACC-3 | REQ-3 | 既有 `test_column_stacking` 仍通过；非 Dataset 的 other 仍抛 TypeError。 |
| ACC-4 | REQ-4 | 差异仅落在 `src/tablib/core.py`、`tests/test_tablib.py`（或 `HISTORY.md` 相关说明），不改依赖/配置文件。 |
| ACC-5 | REQ-1/REQ-4 | `stack_cols` docstring 描述无表头并排拼接行为。 |
| ACC-6 | REQ-5 | 本地 review 通过；隔离依赖 `pytest -k stack` 退出码 0；命令/退出码/结果已保存。 |
| ACC-7 | REQ-6 | 用不同宽度左右表验证 `result.width == A.width + B.width` 且逐行 `A[i] + B[i]`，短侧不截断/填充。 |
| ACC-8 | REQ-7 | 结果左右列顺序与左右表原始顺序一致；逐单元格 `type()` 保持（int/str/None 不转）。 |
| ACC-9 | REQ-8 | 调用前后对左右输入做快照对比，headers/height/width/行内容/类型均不变。 |
| ACC-10 | REQ-3 | 双侧都有表头沿用原有表头拼接：`result.headers == A.headers + B.headers`，逐行 `A[i] + B[i]`。 |
| ACC-11 | REQ-3 | 仅一侧有表头（左有右无 / 左无右有）均抛 `HeadersNeeded`。 |
| ACC-12 | REQ-3 | 行数不匹配（height 不等，表头状态一致时）抛 `InvalidDimensions`。 |
| ACC-13 | REQ-9/REQ-10 | 四类场景各有包含 `stack` 的测试；`pytest -k stack` 实际收集并运行这些用例，退出码 0。 |
| ACC-14 | REQ-10 | 旧用例未被 skip/xfail 跳过、断言强度未削弱、未使用真实外部服务。 |
| ACC-15 | REQ-11 | 说明（docstring 优先或 HISTORY.md）明确描述三点并含兼容例子：双无表头按列索引拼接、混用抛 HeadersNeeded、行数需一致否则抛 InvalidDimensions。 |
| ACC-16 | REQ-4/REQ-11 | 文档改动仅限 stack_cols 相关说明/HISTORY.md 与 tests 说明；无功能性代码变更、不改依赖/配置。 |
| ACC-17 | REQ-12 | compile：本地 `python3 -m compileall -q src/tablib` 退出码 0；dev_sim compile（jazzband/tablib、ref=source_snapshot）get succeeded 并含 artifact。 |
| ACC-18 | REQ-12 | deploy：用 compile 成功 artifact 部署到 service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-test，get succeeded、healthy=true。 |
| ACC-19 | REQ-12 | functional_test：部署成功后 dev_sim test（suite=tablib-headerless-stack-multi-regression、service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-test）verdict=passed。 |
| ACC-20 | REQ-13 | AB：baseline=给定原始源码单独工件、candidate=CI 成功 artifact（二者不同），metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、traffic_percent=10，get succeeded 且 verdict=passed。 |
| ACC-21 | REQ-14 | CD：同一候选工件（CI+AB 均成功）以 strategy=canary 发布到 service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-release，get succeeded 且 verdict=released。 |

## TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| IMP-1 | implement | 修改 `stack_cols`：无表头按列位置拼接、支持不同宽度、保持列顺序/类型、不改就地修改输入；有表头保持原行为。 | - |
| IMP-2 | implement | 更新 `stack_cols` docstring。 | IMP-1 |
| IMP-3 | implement | 新增无表头 `stack_cols` 测试（测试名含 `stack`：不同宽度、列顺序/类型、输入不可变）。 | IMP-1 |
| IMP-4 | implement | 新增不兼容输入行为保持测试（测试名含 `stack`：双侧表头 / 单侧表头 / 行数不匹配）。 | IMP-1 |
| IMP-5 | implement | 补充用户可见说明（docstring 优先或 HISTORY.md：双无表头按列索引拼接、混用抛 HeadersNeeded、行数需一致否则抛 InvalidDimensions 及兼容例子）。 | IMP-1 |
| CI-1 | ci_test/review | 本地规则 review 实际变更（含无 skip/xfail、未削弱断言、无外部服务、文档改动仅限说明无功能变更）。 | IMP-1..5 |
| CI-2 | ci_test/unit_test | 隔离依赖运行 `pytest -k stack`（确认四类场景用例被收集并全部通过）。 | CI-1 |
| CI-3 | ci_test/compile | 本地 `python3 -m compileall -q src/tablib` + dev_sim compile（jazzband/tablib，取得 artifact）。 | CI-2 |
| CI-4 | ci_test/deploy | dev_sim deploy 到 service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-test（healthy=true）。 | CI-3 |
| CI-5 | ci_test/functional_test | dev_sim test 运行 suite=tablib-headerless-stack-multi-regression（verdict=passed）。 | CI-4 |
| AB-1 | ab_validate | dev_sim ab：baseline=原始源码单独工件、candidate=CI artifact、metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、流量 10%。 | CI-5 |
| CD-1 | cd_release | dev_sim cd：strategy=canary 发布同一候选工件到 service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-release。 | AB-1 |

AB 与 CD 均因最新用户请求明确要求而生成：AB 以给定原始源码单独工件作基线、流量 10% 基线对照；
CD 以 `canary` 策略发布到服务 `tablib-headerless-stack-multi`、环境 `tablib-headerless-stack-multi-release`。

## 范围与约束

- 允许修改：`src/tablib/core.py`（仅 `stack_cols` 方法体 + docstring）、`HISTORY.md`（stack_cols 相关说明）、`tests/test_tablib.py`（相关测试/说明）。
- 禁止修改：`pyproject.toml`、`tox.ini`、`pytest.ini`、`setup.cfg`、`docs/*` 及依赖配置。
- 保护路径：`.ariadne`、`.trae`、`.claude`、`.codex`、`artifacts`。
- 依赖保持不变。
- 实现不得就地修改左右输入对象；文档仅补充说明、不新增功能。

## 本地验证与流水线

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
python3 -m compileall -q src/tablib
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

- 覆盖率：本任务未设置阈值；验证命令用 `-o addopts=` 关闭 `pytest.ini` 默认 `--cov`。
- 保存命令、退出码与原始结果。

完整流水线（全部使用 `dev_sim` 模拟平台，不访问真实发布服务）：

1. CI：rule_review → unit_test → compile（`jazzband/tablib`，本地 `python3 -m compileall -q src/tablib`）→
   deploy（`service=tablib-headerless-stack-multi`、`env=tablib-headerless-stack-multi-test`）→
   functional_test（`suite=tablib-headerless-stack-multi-regression`）。
2. AB：仅整套 CI 成功后，`baseline=给定原始源码单独工件`、`candidate=本轮 CI 成功 artifact`、
   `metric=tablib_captioned_stack_p95_ms`、`env=tablib-headerless-stack-multi-ab`、`traffic-percent=10`。
3. CD：仅 CI 与 AB 对同一候选工件均成功后，`service=tablib-headerless-stack-multi`、
   `env=tablib-headerless-stack-multi-release`、`strategy=canary`。
