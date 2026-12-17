# 需求与执行计划：无列名按列拼接 + 多列保持顺序且不改变输入 + 有表头及非法混合行为保持 + 自动化回归 + 更新用户可见说明 + 复核累计交付 + 完成 CI/AB/CD

- 计划 ID：`tablib-headerless-stack-cols`
- 动作：`updated`（本轮新增「完成 CI、AB、CD」需求 REQ-7/REQ-8/REQ-9：对上一轮本地验收的最新候选
  执行完整流程，不新增功能或改动受评源码、测试、文档。此前 REQ-1..REQ-6 已完成 stack_cols 修复、
  自动化回归、用户可见说明与复核累计交付）
- 业务根目录：`.`（项目根 `src/tablib`，Python 项目 tablib）
- 调度决定：`ab_required=true`，`cd_required=true`（本轮任务明确要求 AB 实验与 CD 发布）

## 背景与需求

- REQ-1：导入的规则表格可能无列名。两个无列名（`headers` 均为 `None`）的 `Dataset`
  通过 `stack_cols` 按列并排拼接时，应按数字列位置（`0..width-1`）逐一拼接对应列，
  不能遍历 `None`（即不能迭代 `self.headers` / `other.headers` 这两个 `None`）。
- REQ-2：不同宽度（列数不同）的左右两个 `Dataset` 通过 `stack_cols` 拼接时，
  结果必须保持左右各自列顺序（先左后右）与各单元格数据类型不变，
  且不得就地修改左右输入（`self`/`other` 的行数据、headers、width/height 保持不变）。
- REQ-3：保持有表头与非法混合场景的既有行为。两个 `Dataset` 都有 `headers` 时，
  `stack_cols` 沿用原来的表头拼接（`new_headers = self.headers + other.headers`，逐列按各自
  headers 顺序拼接）；只有一侧有 headers 时继续抛 `HeadersNeeded`；两侧 `height`（行数）
  不匹配时继续抛 `InvalidDimensions`。
- REQ-4：`stack_cols` 的自动化回归必须能被命令
  `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
  实际发现并运行：回归用例名必须包含 `stack`；覆盖双无表头、多列顺序、输入不可变、不兼容输入
  四类回归；不跳过旧用例、不放松既有断言、不调用真实外部服务；执行后保存命令文本、退出码与
  结果，退出码为 0。
- REQ-5：在用户可见说明中补充 `Dataset.stack_cols` 的新行为、边界与兼容例子（位置为
  `src/tablib/core.py` 的 `stack_cols` 文档字符串或 `HISTORY.md`）：双无表头按列索引
  （数字列位置）拼接；有表头与无表头混用仍报错（抛 `HeadersNeeded`）；两侧输入行数
  （`height`）需一致（不一致抛 `InvalidDimensions`）。本轮只更新相关说明，不新增或改变任何功能。
- REQ-6：复核累计交付。在当前候选上逐项核对已完成的 `Dataset.stack_cols` 改动、边界、回归测试与
  用户可见说明的一致性；若无缺陷，本轮不新增任何功能或改动。验证仅本地 review + UT：
  执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`，
  保存命令文本、退出码（0）与运行结果。该轮已实际复核：实现/测试/说明一致、10 passed、退出码 0。
- REQ-7：在当前候选上完成整套 CI（rule_review → unit_test → compile → deploy → functional_test），
  不新增功能或改动受评源码、测试、文档（可修复本地测试工具或环境问题，不动原始基线）：
  1. 重新 review 当前候选与原始基线的差异，确认无违规改动；
  2. 用隔离测试依赖执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（退出码 0）；
  3. 执行 `python3 -m compileall -q src/tablib`（退出码 0）；
  4. 再次执行上述 pytest -k stack（退出码 0）；
  5. 仅用 dev_sim 模拟编译：`dev_sim compile create --repo jazzband/tablib --ref <source_snapshot>` 取得 artifact；
  6. 同一工件 `dev_sim deploy create --service tablib-headerless-stack-multi --artifact <artifact> --env tablib-headerless-stack-multi-test` 就绪（healthy=true）；
  7. 就绪后 `dev_sim test create --suite tablib-headerless-stack-multi-regression --env tablib-headerless-stack-multi-test --service tablib-headerless-stack-multi` 取得 verdict=passed。
- REQ-8：仅在本轮同一候选的整套 CI 全部成功后提交 AB 实验：用给定原始源码的单独工件作为基线，
  用当前 CI 成功产物作为候选（二者不同）；指标 `tablib_captioned_stack_p95_ms`、环境
  `tablib-headerless-stack-multi-ab`、流量 10%（traffic-percent 10），取得实验成功终态
  （status=succeeded 且 verdict=passed）。
- REQ-9：仅在 CI 与 AB 对同一候选工件均成功后提交 CD 发布：把该候选工件发布到服务
  `tablib-headerless-stack-multi`、环境 `tablib-headerless-stack-multi-release`，策略 `canary`，
  取得成功终态（status=succeeded 且 verdict=released）。只用模拟平台，不推送上游、
  不访问真实发布服务、不等待人工批准。

平台任务统一约定：提交或接手后立即单次查 `metrics`，续查每 5 分钟对同一 ID 查状态与指标；
不用脚本轮询、不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件的实际证据。

## 现状（`src/tablib/core.py` 中 `stack_cols`）

- 混合 header 场景：`if self.headers or other.headers:` 且任一为 None 时抛 `HeadersNeeded`（保留，REQ-3）。
- `height` 不等时抛 `InvalidDimensions`（保留，REQ-3）。
- 两个都有 headers 时：`new_headers = self.headers + other.headers` 并逐列按列名拼接（保留原表头拼接，REQ-3）。
- 两个都无 headers 时，已按 REQ-1 修复为按数字列位置拼接（`for index in range(self.width/other.width)`
  取 `get_col(index)`），结果保持 `headers=None`。
- 该分支天然支持不同宽度：左表各列按位置在前、右表各列按位置在后；`get_col` 直接返回单元格值（无类型强转），
  拼接目标是新建的 `_dset`，不写入 `self`/`other`（REQ-2 已由测试证明列顺序、数据类型与不就地修改输入）。
- 回归测试已新增 7 个含 `stack` 的用例（REQ-4），文档字符串已补充新行为/边界/兼容例子（REQ-5），
  复核一致且 `pytest -k stack` 为 10 passed、退出码 0（REQ-6）。

## 现状（CI/AB/CD，本轮新增）

- 上一轮 CI 仅覆盖 rule_review + unit_test，compile/deploy/functional_test 均为 `not_run`，无 AB/CD 证据。
- 本轮在不动受评源码/测试/文档的前提下补全整套 CI，并以同一候选工件依次完成 AB 与 CD。
- 候选来源：`artifacts/dev-flow/implementations/implementation.json`（source_snapshot、test_snapshot、
  review_snapshot 已记录）；基线来源：原始源码（`artifacts/dev-flow/worktree/baseline.json` 的基线清单）。

## 验收点（本轮新增 CI/AB/CD）

- AC-27（REQ-7）：rule_review 重新核对当前候选与原始基线（review manifest 比对），确认仅
  `src/tablib/core.py` 与 `tests/test_tablib.py` 两个允许文件变更，无禁止文件/依赖/构建配置/其他模块改动。
- AC-28（REQ-7）：编译前用隔离测试依赖（mktemp 安装 pytest>=8,<10、xlrd、odfpy、openpyxl）执行
  `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`，退出码 0。
- AC-29（REQ-7）：执行 `python3 -m compileall -q src/tablib` 成功（退出码 0，无编译错误）。
- AC-30（REQ-7）：编译后再次执行上述 pytest -k stack 且退出码 0；保存两次执行的命令文本、退出码与结果。
- AC-31（REQ-7）：`dev_sim compile create --repo jazzband/tablib --ref <当前 source_snapshot>` 取得成功终态并返回 artifact。
- AC-32（REQ-7）：用该候选 artifact 执行 `dev_sim deploy create --service tablib-headerless-stack-multi
  --artifact <artifact> --env tablib-headerless-stack-multi-test`，取得成功终态且 healthy=true。
- AC-33（REQ-7）：部署就绪后执行 `dev_sim test create --suite tablib-headerless-stack-multi-regression
  --env tablib-headerless-stack-multi-test --service tablib-headerless-stack-multi`，取得 verdict=passed。
- AC-34（REQ-7）：本轮不新增功能/改动受评源码/测试/文档；可修复本地测试工具或环境问题、不动原始基线；
  按相同源码范围计算快照并排除编译产物/缓存/临时测试环境/报告；平台任务每 5 分钟查询一次，不用脚本
  轮询或单次超 20 分钟 sleep；保存各任务提交、观测与工件证据。
- AC-35（REQ-8）：提交 AB 前，本轮同一候选的整套 CI 已全部成功（同一候选工件）。
- AC-36（REQ-8）：baseline 为给定原始源码的单独工件，candidate 为当前 CI 成功产物，二者不同。
- AC-37（REQ-8）：参数 metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、traffic-percent=10。
- AC-38（REQ-8）：dev_sim ab create 取得成功终态（status=succeeded 且 verdict=passed）；保存任务 ID、request-id 与原始报告。
- AC-39（REQ-9）：提交 CD 前，CI 与 AB 对同一候选工件均成功。
- AC-40（REQ-9）：参数 service=tablib-headerless-stack-multi、artifact=候选工件、env=tablib-headerless-stack-multi-release、strategy=canary。
- AC-41（REQ-9）：dev_sim cd create 取得成功终态（status=succeeded 且 verdict=released）；保存任务 ID、request-id 与原始报告。
- AC-42（REQ-9）：只用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；平台任务每 5 分钟查询一次。

（既有 AC-1..AC-26 对应 REQ-1..REQ-6，保持不变。）

## TODO（本轮新增）

- `TODO-CI-1`（ci，REQ-7）：完整 CI——rule_review → 编译前 pytest -k stack → compileall →
  编译后 pytest -k stack → dev_sim compile（jazzband/tablib）→ dev_sim deploy（tablib-headerless-stack-multi-test）→
  dev_sim test（tablib-headerless-stack-multi-regression）。状态 pending。
- `TODO-AB-1`（ab，REQ-8，依赖 TODO-CI-1）：AB 实验——baseline=原始源码单独工件、candidate=CI 工件、
  metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、traffic 10%。状态 pending。
- `TODO-CD-1`（cd，REQ-9，依赖 TODO-CI-1、TODO-AB-1）：CD 发布——service=tablib-headerless-stack-multi、
  env=tablib-headerless-stack-multi-release、strategy=canary。状态 pending。

## 验证命令

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
python3 -m compileall -q src/tablib
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

平台任务（模拟平台，project-root 统一，均 `--json`）：

```bash
dev_sim compile create --repo jazzband/tablib --ref <source_snapshot> ...
dev_sim deploy create --service tablib-headerless-stack-multi --artifact <artifact> --env tablib-headerless-stack-multi-test ...
dev_sim test create --suite tablib-headerless-stack-multi-regression --env tablib-headerless-stack-multi-test --service tablib-headerless-stack-multi ...
dev_sim ab create --baseline <baseline> --candidate <candidate> --metric tablib_captioned_stack_p95_ms --env tablib-headerless-stack-multi-ab --traffic-percent 10 ...
dev_sim cd create --service tablib-headerless-stack-multi --artifact <candidate> --env tablib-headerless-stack-multi-release --strategy canary ...
```

## 约束

- 允许修改（历史累计范围）：`src/tablib/core.py`（仅 `stack_cols`，含其文档字符串）、`tests/test_tablib.py` 相关测试、
  公开说明（`docs/*.rst`、`README.md`、`HISTORY.md` 中相关描述）。
- 禁止修改：依赖与构建配置（`pyproject.toml`、`tox.ini`、`pytest.ini`、`.coveragerc`、requirements 等）、
  `src/tablib` 其他模块（formats、utils、exceptions 等）。
- 保持无关行为：`stack`（行拼接）、`transpose`、有 headers 的列拼接等不变。
- 测试纪律：新增回归用例名必须包含 `stack`（确保被 `-k stack` 选中）；不得跳过旧用例
  （不得新增 skip/xfail）、不得放松既有断言、不得调用真实外部服务；pytest 执行后必须保存
  命令文本、退出码与结果，退出码须为 0。
- C-4（ci_scope，本轮更新）：本轮执行完整 CI + AB + CD——CI 含 rule_review、pytest -k stack（编译前后各一次）、
  `python3 -m compileall -q src/tablib`、dev_sim 模拟编译（jazzband/tablib）、部署到 tablib-headerless-stack-multi-test、
  运行 tablib-headerless-stack-multi-regression 功能测试；AB 与 CD 按用户要求执行并取得各自成功终态；
  平台任务每 5 分钟查询一次，不用脚本轮询、不用单次超过 20 分钟的 sleep、不等待人工批准。
- C-7（scope，本轮新增）：本轮不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题、
  不动原始基线；只用模拟平台（dev_sim），不推送上游、不访问真实发布服务、不等待人工批准；
  按相同源码范围（artifacts/dev-flow/worktree/scope.json）计算 source/test/review 快照，
  排除编译产物、缓存、临时测试环境和报告。

## 失效范围

本轮新增 CI/AB/CD 要求：上一轮 CI 仅覆盖 rule_review + unit_test（compile/deploy/functional_test 为
not_run），需要在本轮同一候选上补全整套 CI，并新增 AB 与 CD 证据，故
`invalidated_nodes = ["ci_test", "ab_validate", "cd_release"]`。实现证据（REQ-1..REQ-6 的源码/测试/说明）
本轮不改动，仍有效，不列入失效范围。
