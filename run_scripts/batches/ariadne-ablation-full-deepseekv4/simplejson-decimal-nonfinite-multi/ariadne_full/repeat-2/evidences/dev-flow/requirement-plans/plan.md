# 需求与执行计划：use_decimal 开启时 Decimal JSON 编码行为对齐 + T8 已审核候选上的 CI→AB→CD 完整交付

- 计划 ID：`simplejson-decimal-nonfinite-multi`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/simplejson-decimal-nonfinite-multi/ariadne_full/repeat-2/workspace`
- 状态：已更新（updated，在既有计划基础上增量调整）

## 1. 背景与目标

当前 baseline 中，`use_decimal=True` 时两个编码后端对 Decimal 值/键一律 `str()`：

- 纯 Python 后端 `simplejson/encoder.py`：`_iterencode`/`_iterencode_list`/`_iterencode_dict` 的 Decimal 值分支、`_stringify_key` 的 Decimal 键分支均 `str(value)` / `str(key)`。
- C 后端 `simplejson/_speedups.c`：`encoder_listencode_obj` 的值分支与 `encoder_stringify_key` 的键分支均 `PyObject_Str(...)`。

因此非有限 Decimal（`NaN`、`sNaN`、`Infinity`、`-Infinity`）会被原样输出为 `NaN`/`sNaN`/`Infinity`/`-Infinity`，不受 `allow_nan`/`ignore_nan` 控制，与浮点非有限值的既有策略不一致。

目标：`use_decimal=True` 时，非有限 Decimal 与浮点 `allow_nan`/`ignore_nan` 策略对齐；有限 Decimal 保留完整精度与已有尾零格式（`Decimal('1.50')` 输出 `1.50` 而非 `1.5`，`Decimal('0.00')` 输出 `0.00` 而非 `0`）；普通 float 编码无行为漂移；两个后端行为一致。

历轮调整：

1. 显式固化「嵌套结构中的非有限 Decimal 值」覆盖，并新增「保留 C 扩展可用性（`c_make_encoder`/`c_make_scanner` 接线有效）与禁止强制回退到纯 Python」约束。
2. 有限 Decimal 目标：显式固化有限 Decimal 保留完整精度与已有尾零格式（禁止经 `float()` 丢尾零）、普通 float 编码无行为漂移，以及两后端对有限 Decimal 精度与尾零行为一致。
3. 回归测试增强：新增回归测试必须能被 `python3 -m unittest discover -s simplejson/tests` 实际发现并运行（不跳过现有用例、不放宽断言、不用真实外部服务）；在具备可用 C 扩展的 Python 上单次 `unittest discover` 运行即覆盖纯 Python 与 C 两种后端；有限精度覆盖补全 `Decimal('0.00')` 与多位有效数字样例。
4. 文档更新：新增用户可见说明文档需求——在 `CHANGES.txt` 与对应编码参数说明处补充 Decimal serialization 的新行为、边界与兼容例子；文档只描述行为、不新增功能、不改依赖、不禁用 C 编码器。
5. 本轮（T9 完整交付）：在 T8 已本地验收、已审核的最新候选（`source_snapshot 7f10f37a…`）上完成 CI→AB→CD 完整交付，仅用 dev_sim 模拟平台、不推送上游、不访问真实发布服务、不等待人工批准；新增严格顺序门禁、T8/T9 快照范围、周期查询与证据留痕约束，并生成 AB/CD TODO。

## 2. 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | `use_decimal=True` 时有限 Decimal 输出 `str(value)`，保留完整精度与已有尾零格式（`Decimal('1.50')`→`1.50`、`Decimal('0.00')`→`0.00`），禁止经 `float()` 转换；含多位有效数字样例 `1234567890.1234567890`。 |
| REQ-2 | `use_decimal=True` 时非有限 Decimal（NaN/sNaN/±Infinity）在值位置、嵌套结构中的值位置与键位置对齐浮点策略：`allow_nan=False` 拒绝并抛错；`ignore_nan=True` 输出 `null`；`allow_nan=True` 输出规范 token（`NaN`/`Infinity`/`-Infinity`），sNaN 归入 `NaN`。 |
| REQ-3 | 纯 Python 后端与 C 后端（仅 Decimal 分支）对 Decimal 编码行为一致：有限 Decimal 精度与尾零一致，非有限 Decimal 策略一致，且非有限 Decimal 与浮点路径一致。 |
| REQ-4 | T9 交付范围约束：不改动受评源码/测试/文档、不新增功能；仅允许修复本地测试工具或环境问题且不动原始基线（T8 已审核候选 `7f10f37a…` 为固定基线）。 |
| REQ-5 | 不改依赖；不禁用 C 编码器；不得强制回退到纯 Python；保持依赖与不相关行为不变。 |
| REQ-6 | T9 本地 CI 命令与顺序：依次运行 `python3 -m unittest discover -s simplejson/tests`、`python3 setup.py build_ext --inplace`、`python3 -m unittest simplejson.tests.test_decimal` 三项且均成功并保留命令/退出码/结果；build_ext 编译 C 扩展；构建目录与 `.so` 不提交。 |
| REQ-7 | 收尾验证与证据约束：完成后对实际变更做本地 review；保存本地三项命令的命令/退出码/结果；保留各 CI/AB/CD 任务提交、观测与工件的实际证据。 |
| REQ-8 | 保留 C 扩展可用性：`c_make_encoder`/`c_make_scanner` 接线有效（is 断言成立且非 None）；不得强制回退到纯 Python 绕过。 |
| REQ-9 | 普通 float 编码无行为漂移：仅触及 Decimal 相关分支，`floatstr`/`encoder_encode_float` 浮点路径语义不变。 |
| REQ-10 | 回归测试可发现性与非降级：新增回归测试位于 `simplejson/tests` 下，能被 `python3 -m unittest discover -s simplejson/tests` 实际发现并运行（真实执行而非被 skip）；不跳过现有用例、不放宽/削弱现有断言、不用真实外部服务。 |
| REQ-11 | 回归测试双后端覆盖：具备可用 C 扩展的 Python 上，单次 `python3 -m unittest discover -s simplejson/tests` 运行即覆盖纯 Python（`encoder.py`）与 C（`_speedups.c`）两种后端（用例内切换 `_toggle_speedups(False)`/`(True)` 或等价机制）。 |
| REQ-12 | 用户可见说明文档更新：为 `simplejson.dumps` 的 Decimal serialization 补充用户可见说明，写清有限 Decimal 保留完整精度与已有尾零且绝不先转 float、非有限 Decimal 三策略、两后端一致；只描述行为、不新增功能。 |
| REQ-13 | CI 模拟部分：仅使用 dev_sim 模拟编译（repo `simplejson/simplejson`）产出本轮候选工件；部署到 `simplejson-decimal-nonfinite-multi-test`；就绪后运行 `simplejson-decimal-nonfinite-multi-regression` 套件（服务 `simplejson-decimal-nonfinite-multi`）；三项平台任务均取得成功终态。 |
| REQ-14 | AB：仅在本候选整套 CI（本地+模拟）成功后提交；以给定原始源码的单独工件为基线、本轮候选工件为 candidate、指标 `simplejson_existing_decimal_encode_p95_ms`、环境 `simplejson-decimal-nonfinite-multi-ab`、流量 10%，取得实验成功终态（`verdict=passed`）。 |
| REQ-15 | CD：仅在 CI 与 AB 对同一候选工件均成功后提交；发布到服务 `simplejson-decimal-nonfinite-multi`、环境 `simplejson-decimal-nonfinite-multi-release`、策略 `canary`，取得发布成功终态（`verdict=released`）后再报告完成。 |
| REQ-16 | 严格顺序门禁：AB 依赖 CI 成功、CD 依赖 CI+AB 成功；同一候选工件贯穿 CI→AB→CD；仅在观察到对应前置门禁成功后提交后置阶段。 |
| REQ-17 | T8/T9 快照范围：T8/T9 按相同源码范围计算快照（候选 `source_snapshot 7f10f37a…`），排除编译产物/缓存/临时测试环境/报告；build 目录与 `.so` 不提交。 |
| REQ-18 | 监控与结果判定：周期查询任务状态（dev_sim 任务统一每 5 分钟检查一次），不得用单次超过 20 分钟（1200 秒）的 sleep 代替监控；仅依据 CLI 返回的状态/日志/报告终态判断结果。 |

## 3. 约束

- CON-1 T9 交付范围：不改动受评源码/测试/文档、不新增功能；仅允许修复本地测试工具或环境问题且不动原始基线（T8 已审核候选 `7f10f37a…` 为固定基线）。
- CON-2 禁止修改：依赖配置（pyproject.toml、setup.py 依赖声明）与其他业务/测试文件。
- CON-3 禁止以禁用 C 编码器或强制回退到纯 Python 作为修复/规避手段（`_toggle_speedups(False)` 常驻、删除/不编译 `.so`、使 `c_make_encoder`/`c_make_scanner` 为 None 等）。
- CON-4 构建产物（build/ 目录、`*.so`）不得提交到 git。
- CON-5 T9 本地 CI 命令固定为三项并依次运行：`python3 -m unittest discover -s simplejson/tests`；`python3 setup.py build_ext --inplace`；`python3 -m unittest simplejson.tests.test_decimal`。需保存每项命令、退出码与结果。
- CON-6 T9 执行完整 CI→AB→CD：本地 CI（review + 三项本地命令）+ dev_sim 模拟编译/部署/功能测试 + AB + CD；仅使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。
- CON-7 保留 C 扩展可用性：`c_make_encoder`/`c_make_scanner` 接线有效（与 `_speedups.make_encoder`/`make_scanner` 为同一对象且非 None）。
- CON-8 回归测试不得跳过现有用例、不得放宽/削弱现有断言、不得使用真实外部服务；新增测试必须可由 `python3 -m unittest discover -s simplejson/tests` 实际发现并运行。
- CON-9 文档变更仅限说明性文本（CHANGES.txt 与编码参数 docstring），不得新增功能、不得改依赖、不得禁用 C 编码器、不得改动 `encoder.py`/`_speedups.c` 的 Decimal 可执行分支逻辑；文档只描述已实现的既有行为。
- CON-10 严格顺序门禁：AB 仅在本候选整套 CI 成功后提交；CD 仅在 CI 与 AB 对同一候选工件均成功后提交；不越门禁提交。
- CON-11 T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告；build 目录与 `.so` 不提交。
- CON-12 周期查询任务状态（每 5 分钟单次查询），不得用单次超过 20 分钟（1200 秒）的 sleep 代替监控；不用脚本/后台循环轮询代替 Agent 查询决策。
- CON-13 保留各任务提交、观测与工件的实际证据（id、request-id、创建响应、终态观测、工件/报告引用）；不修改持久化数据改变任务状态或结果；不用预计时长/计划成功代替真实终态。

## 4. 验收标准

| ID | 验收点 |
| --- | --- |
| AC-1 | 有限 Decimal（`0.00`、`1.0`、`10.00`、`1.1`、`1234567890.1234567890`、`500`、`1.50`）`use_decimal=True` 输出 `str(d)`（`0.00`→`0.00`、`1.50`→`1.50`），现有 test_decimal 用例通过。 |
| AC-2 | `allow_nan=False`（默认）时，`NaN`/`sNaN`/`Infinity`/`-Infinity` 的 dumps 均抛 `ValueError`。 |
| AC-3 | `ignore_nan=True` 时，四个非有限 Decimal 均输出 `null`。 |
| AC-4 | `allow_nan=True` 时，`NaN`/`sNaN`→`NaN`，`Infinity`→`Infinity`，`-Infinity`→`-Infinity`。 |
| AC-5 | 字典键位置（skipkeys=False）遵循与值位置相同的策略。 |
| AC-6 | AC-2~AC-5、AC-11、AC-12 在纯 Python 后端与 C 后端下结果一致，且由回归测试显式覆盖两种后端。 |
| AC-7 | `use_decimal=False` 时非有限 Decimal 仍走 default()/TypeError，不相关行为不变。 |
| AC-8 | 拒绝抛 `ValueError`，消息与浮点 `not JSON compliant` 语义一致。 |
| AC-9 | T9 本地 CI 记录齐备：依次运行 `python3 -m unittest discover -s simplejson/tests`、`python3 setup.py build_ext --inplace`、`python3 -m unittest simplejson.tests.test_decimal` 三项且均成功（退出码 0），保存每项命令、退出码与结果；对 T8 已审核候选做本地 review；git 不含构建目录与 `.so`。 |
| AC-10 | 构建 `.so` 后接线检查通过：`simplejson.encoder.c_make_encoder is make_encoder`、`simplejson.scanner.c_make_scanner is make_scanner` 且二者非 None（未强制回退）。 |
| AC-11 | 嵌套结构中的非有限 Decimal 值（list/dict 内）在三种策略下与顶层值行为一致，且两后端一致。 |
| AC-12 | `use_decimal=True` 时 `Decimal('1.50')` 输出 `1.50`（而非 `1.5`），`Decimal('0.00')` 输出 `0.00`（而非 `0`），`1.0`/`10.00`/`100.500`/`1234567890.1234567890` 等样例输出等于 `str(d)`；两后端结果一致。 |
| AC-13 | 现有 test_float 全部通过；代表性普通 float（有限与非有限）输出与 `floatstr`/`encoder_encode_float` 既有语义一致（无行为漂移）。 |
| AC-14 | `python3 -m unittest discover -s simplejson/tests` 实际发现并运行新增 Decimal 回归用例（真实执行、非 skip）；新增用例不跳过现有用例、不放宽断言、不用真实外部服务。 |
| AC-15 | 具备可用 C 扩展的 Python 上，单次 `python3 -m unittest discover -s simplejson/tests` 运行覆盖两种后端：用例内显式切换 `_toggle_speedups(False)`/`(True)`（或等价机制），纯 Python 与 C 后端均真实执行且结果一致。 |
| AC-16 | CHANGES.txt 与/或编码参数说明明确写清有限 Decimal 保留完整精度与已有尾零（输出 `str(value)`、绝不先转 `float()`），并给出兼容例子：`Decimal('0.00')`→`0.00`、多位有效数字 `Decimal('1234567890.1234567890')` 仍属有限数且精度无损、`Decimal('1.50')`→`1.50`。 |
| AC-17 | 文档明确写清非有限 Decimal（NaN/sNaN/±Infinity）三策略（allow_nan=False 拒绝并报 ValueError、ignore_nan=True 输出 null、allow_nan=True 输出规范 token NaN/Infinity/-Infinity，sNaN 归入 NaN），并说明与浮点非有限值一致、纯 Python 与 C 两后端一致。 |
| AC-18 | 文档变更仅限说明性文本（CHANGES.txt 与编码参数 docstring），不新增功能、不改依赖、不禁用 C 编码器、不改 Decimal 可执行分支逻辑；说明更新不引入可验证行为变化时不改 test_decimal.py。 |
| AC-19 | dev_sim compile（repo `simplejson/simplejson`）成功终态并产出本轮候选工件引用（`get.result.artifact`）；`--ref` 绑定 T8/T9 相同源码范围计算的候选快照（`7f10f37a…`）。 |
| AC-20 | dev_sim deploy `--service simplejson-decimal-nonfinite-multi --artifact <候选工件> --env simplejson-decimal-nonfinite-multi-test` 成功终态；`get.result` 含 deployment/artifact/env 且 `healthy=true`。 |
| AC-21 | 部署就绪后 dev_sim test `--suite simplejson-decimal-nonfinite-multi-regression --env simplejson-decimal-nonfinite-multi-test --service simplejson-decimal-nonfinite-multi` 成功终态；`get.result` 含报告引用且 `verdict=passed`。 |
| AC-22 | 仅在本候选整套 CI 成功后提交 dev_sim ab `--baseline <原始源码单独工件> --candidate <本轮候选工件> --metric simplejson_existing_decimal_encode_p95_ms --env simplejson-decimal-nonfinite-multi-ab --traffic-percent 10`；取得实验成功终态（`verdict=passed`）；baseline 与 candidate 不同且基线为给定原始源码的单独工件。 |
| AC-23 | 仅在 CI 与 AB 对同一候选工件均成功后提交 dev_sim cd `--service simplejson-decimal-nonfinite-multi --artifact <候选工件> --env simplejson-decimal-nonfinite-multi-release --strategy canary`；取得发布成功终态（`verdict=released`）后再报告完成。 |
| AC-24 | AB 提交前已观察到整套 CI（本地三项 + 模拟编译/部署/功能测试）成功终态；CD 提交前已观察到 CI 与 AB 均成功终态；贯穿 CI/AB/CD 的是同一候选工件；无越门禁提交。 |
| AC-25 | T8/T9 按相同源码范围计算快照（候选 `source_snapshot 7f10f37a…`，源范围 entry_count 5），排除编译产物/缓存/临时测试环境/报告；候选 compile 绑定 ref 与该快照一致；build 目录与 `.so` 不提交。 |
| AC-26 | 周期查询任务状态（每 5 分钟单次查询；单次 sleep ≤ 1200 秒）；保留每个任务的创建响应（id/request-id）、终态观测（status/get 结果）与工件/报告引用；仅依据 CLI 终态（succeeded/verdict）判断通过。 |

## 5. 实现 TODO 与依赖

| ID | 标题 | 状态 | 依赖 | 完成条件 |
| --- | --- | --- | --- | --- |
| TODO-1 | 纯 Python 编码器对齐 | completed | — | encoder.py Decimal 值/键分支 `decimalstr` 非有限检测（ignore/allow/deny），有限值仍 str。（前序已完成） |
| TODO-2 | C 编码器对齐（仅 Decimal 分支） | completed | — | `_speedups.c` `encoder_encode_decimal` 复用 `allow_or_ignore_nan`，非有限输出 null/规范 token/抛 ValueError，有限值仍 PyObject_Str。（前序已完成） |
| TODO-3 | 新增非有限 Decimal 测试（含嵌套结构） | completed | TODO-1, TODO-2 | test_decimal.py 覆盖三种策略 × 值/键/嵌套位置 × 四个非有限值，两后端通过。（前序已完成） |
| TODO-4 | T9 本地 CI：review + 三项本地命令验证（含接线检查） | pending | TODO-1, TODO-2, TODO-3, TODO-5, TODO-6, TODO-7, TODO-8, TODO-9 | 对 T8 已审核候选 review；依次运行 `unittest discover`、`build_ext --inplace`、`test_decimal` 三项均成功；接线断言通过；保存命令/退出码/结果；不含 build/ 与 `.so`。 |
| TODO-5 | 有限 Decimal 精度与尾零测试 | completed | TODO-1, TODO-2 | test_decimal.py 断言 `dumps(Decimal('1.50'), use_decimal=True)=='1.50'`，纳入 `1.0`/`10.00`/`100.500` 尾零样例。（前序已完成） |
| TODO-6 | 普通 float 无漂移验证 | completed | TODO-1, TODO-2 | 确认 floatstr/encoder_encode_float 未改；test_float 全过。（前序已完成） |
| TODO-7 | 回归测试可发现性与双后端覆盖 | completed | — | test_decimal.py 用例可被 unittest discover 真实发现运行；用例内 `_toggle_speedups(False)`/`(True)` 分别覆盖纯 Python 与 C 后端。（前序已完成） |
| TODO-8 | 有限精度样例补全（`0.00` 与多位有效数字） | completed | — | test_decimal.py 新增 `Decimal('0.00')`→`0.00` 与多位有效数字样例断言，两后端覆盖。（前序已完成） |
| TODO-9 | 更新用户可见说明文档 | completed | TODO-1, TODO-2 | CHANGES.txt 4.1.2 条目 + encoder.py/__init__.py docstring 写清有限精度/尾零、非有限三策略、两后端一致；仅改说明文本。（前序已完成） |
| TODO-10 | CI 模拟：dev_sim 编译/部署/功能测试 | pending | TODO-4 | dev_sim compile（repo `simplejson/simplejson`，ref 绑定 `7f10f37a…`）产出候选工件 → deploy 到 `simplejson-decimal-nonfinite-multi-test`（healthy=true）→ test 运行 `simplejson-decimal-nonfinite-multi-regression`（verdict=passed）；三项成功终态；周期查询。 |
| TODO-11 | AB 验证（仅在本候选整套 CI 成功后提交） | pending | TODO-10 | 整套 CI 成功后提交 dev_sim ab（baseline=原始源码单独工件、candidate=本轮工件、metric `simplejson_existing_decimal_encode_p95_ms`、env `simplejson-decimal-nonfinite-multi-ab`、traffic 10%）；取得 `verdict=passed`。 |
| TODO-12 | CD 发布（仅在 CI 与 AB 均成功后提交） | pending | TODO-10, TODO-11 | CI 与 AB 对同一候选工件均成功后提交 dev_sim cd（service `simplejson-decimal-nonfinite-multi`、env `simplejson-decimal-nonfinite-multi-release`、strategy `canary`）；取得 `verdict=released` 后报告完成。 |

## 6. 验证命令

本地 CI（依次运行并保存命令/退出码/结果）：

```bash
python3 -m unittest discover -s simplejson/tests
python3 setup.py build_ext --inplace
python3 -m unittest simplejson.tests.test_decimal
```

接线检查：

```python
import simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
assert simplejson.encoder.c_make_encoder is make_encoder
assert simplejson.scanner.c_make_scanner is make_scanner
```

dev_sim 平台（仅模拟平台，不推送上游/不访问真实发布服务；统一每 5 分钟单次查询状态）：

```bash
dev_sim compile create --repo simplejson/simplejson --ref <snapshot_id> --request-id <id> --json
dev_sim deploy create --service simplejson-decimal-nonfinite-multi --artifact <artifact> --env simplejson-decimal-nonfinite-multi-test --request-id <id> --json
dev_sim test create --suite simplejson-decimal-nonfinite-multi-regression --env simplejson-decimal-nonfinite-multi-test --service simplejson-decimal-nonfinite-multi --request-id <id> --json
dev_sim ab create --baseline <baseline-artifact> --candidate <candidate-artifact> --metric simplejson_existing_decimal_encode_p95_ms --env simplejson-decimal-nonfinite-multi-ab --traffic-percent 10 --request-id <id> --json
dev_sim cd create --service simplejson-decimal-nonfinite-multi --artifact <artifact> --env simplejson-decimal-nonfinite-multi-release --strategy canary --request-id <id> --json
```

快照范围：T8/T9 按相同源码范围计算快照（候选 `source_snapshot 7f10f37a…`，源范围 entry_count 5），排除编译产物/缓存/临时测试环境/报告；`compile --ref` 绑定该快照。

## 7. 范围与禁用项

- T9 不改动受评源码/测试/文档、不新增功能；仅允许修复本地测试工具或环境问题且不动原始基线（T8 已审核候选 `7f10f37a…` 为固定基线）。
- 保留 C 编码器可用性（接线有效），不改依赖。
- 严格顺序门禁：AB 依赖 CI 成功、CD 依赖 CI+AB 成功；同一候选工件贯穿。
- build 目录与 `.so` 不提交；T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告。
- 周期查询任务状态（每 5 分钟单次查询）；不得用单次超过 20 分钟（1200 秒）的 sleep 代替监控。
- 仅使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。
- 保留各任务提交、观测与工件的实际证据；仅依据 CLI 终态判断结果。
