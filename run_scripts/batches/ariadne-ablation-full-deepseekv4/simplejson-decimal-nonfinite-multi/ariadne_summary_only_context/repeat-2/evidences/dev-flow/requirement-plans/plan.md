# simplejson Decimal 序列化说明文档补充需求计划（plan-simplejson-decimal-nonfinite，仅文档变更）

## 需求背景

- 项目：simplejson（JSON 编码库，纯 Python 后端 + C 加速后端）。
- 当前任务收敛为**仅说明文档范围**：在 `CHANGES.txt` 与对应编码参数说明中补充 `simplejson.dumps` 对 Decimal 序列化的新行为、边界与兼容性示例。
- 说明目标：
  1. **新行为/边界/兼容性示例**：非有限 Decimal（`NaN`/`sNaN`/`Infinity`/`-Infinity`）在 `use_decimal=True` 下遵循与 float 相同的 `allow_nan`/`ignore_nan` 策略；有限 vs 非有限的边界；值/键/嵌套位置。
  2. **有限 Decimal 无变化**：有限 Decimal 输出等于 `str(Decimal)`，保留精度与已有尾零格式（`'1.0'→'1.0'`、`'10.00'→'10.00'`、`'0.000'→'0.000'`、`'1E+2'→'1E+2'`），注明“无变化”。
  3. **NaN/sNaN/Infinity 在两种参数下写清**：`allow_nan=True`（且未设 `ignore_nan`）→ `NaN`/`NaN`（sNaN 归一）/`Infinity`/`-Infinity`；`ignore_nan=True` → `null`；`allow_nan=False`（simplejson 默认）→ `ValueError`。
- 约束：变更仅限说明文档、不新增功能；本轮验证为本地 review 与 `python3 -m unittest discover -s simplejson/tests`（保存命令文本、退出码与结果）；不执行编译、部署、功能测试、AB/CD（不生成 AB/CD TODO）。
- 注意：simplejson 的 `allow_nan` **默认为 False**（与 stdlib json 默认 True 不同）；`sNaN` 归一为 `NaN`（JSON 无 sNaN token）。

## 文档落点（对应编码参数说明）

- `CHANGES.txt` Unreleased 段：已存在非有限 Decimal 行为条目（保留/校对，必要时补充兼容性示例）。
- `simplejson/encoder.py`：`JSONEncoder.__init__` docstring 的 `allow_nan`(179-183)/`use_decimal`(209-211)/`ignore_nan`(239-242)，当前仅描述 float。
- `simplejson/__init__.py`：`dumps()`/`dump()` docstring 的 `allow_nan`/`use_decimal`/`ignore_nan`，当前仅描述 float。
- `index.rst`：dumps/dump/JSONEncoder 参数段（`allow_nan` 221-230、`use_decimal` 268-269、`ignore_nan` 304-307；JSONEncoder `allow_nan` 636-644、`ignore_nan` 704-707）与『Infinite and NaN Number Values』示例（862-888），当前仅描述 float。

## 需求（Requirements）

- **R1** 文档须明确有限 Decimal 精度保持原有行为、无变化（输出等于 `str(Decimal)`、保留尾零格式，不转 float、不丢尾零、不改写表示），含兼容性示例。
- **R2** 文档须写清 `NaN`/`sNaN`/`Infinity`/`-Infinity` 在 `allow_nan` 与 `ignore_nan` 下的具体行为（allow_nan 字面量 / ignore_nan null / 默认 ValueError；sNaN 归一为 NaN；键/嵌套与顶层一致）。
- **R3** 文档须说明纯 Python 与 C 后端行为一致。
- **R4** 文档须准确反映旧接口与默认值不变（`use_decimal=True`、`allow_nan=False`、`ignore_nan=False`；allow_nan 默认 False 与 stdlib json 不同）。
- **R5** 文档须说明普通 float 编码无漂移。
- **R6** 在 `CHANGES.txt`（Unreleased）与对应编码参数说明（docstring / index.rst）中补充 Decimal 序列化的新行为、边界与兼容性示例。
- **R7** 变更仅限相关说明文档，不新增功能、不改任何运行时代码行为。

## 验收（Acceptance）

- **AC1** `CHANGES.txt` 与对应编码参数说明含 Decimal 序列化的新行为、边界与兼容性示例。
- **AC2** 文档明确有限 Decimal 精度保持原有行为、无变化（`str(d)` 语义、尾零格式），含示例。
- **AC3** 文档写清 `NaN`/`sNaN`/`Infinity`/`-Infinity` 在 `allow_nan`/`ignore_nan` 下的具体行为（含 sNaN 归一、默认 ValueError、键/嵌套一致）。
- **AC4** 文档准确说明双后端一致、默认值不变、float 无漂移，且与实现一致。
- **AC5** 变更仅限说明文档、无新增功能（git diff 仅文档文件；docstring 修改不改变运行行为；`_speedups.c` 与 `tests/*` 不被改动）。
- **AC6** 本地 review + 执行 `python3 -m unittest discover -s simplejson/tests`，退出码 0，保存命令文本、退出码与结果到固定产物路径（`artifacts/dev-flow/ci-tests/unit-test/attempts/NNNN/{unittest.log.txt, unittest.exitcode.txt, report.md, meta.json}`）。

## TODO（仅文档变更范围）

- **T1** `CHANGES.txt` Unreleased 段校对/补充 Decimal 序列化说明（三策略、有限无变化、float 无漂移、兼容性示例）。
- **T2** `simplejson/encoder.py`（`JSONEncoder.__init__` docstring）与 `simplejson/__init__.py`（`dumps()`/`dump()` docstring）补充 `allow_nan`/`ignore_nan`/`use_decimal` 对 Decimal 的说明（仅改 docstring）。
- **T3** `index.rst` 同步编码参数说明与示例（dumps/dump/JSONEncoder 的 allow_nan/ignore_nan/use_decimal 段落，必要时 Infinite and NaN 示例补充 Decimal 例子）。
- **T4** 本地 review + 执行 `python3 -m unittest discover -s simplejson/tests`，保存命令文本、退出码与结果，确认退出码 0 且全部通过（不产生代码变更）。

> 原实现/测试类 TODO（`encoder.py`、`_speedups.c` 改动、`test_decimal.py` 新增用例、独立接口 review）已移出本轮范围——本轮仅说明文档变更；实现已含非有限 Decimal 处理与有限精度保留，文档仅准确描述并回归验证该行为。

## 约束（Constraints）

- **C1** 改动范围仅限说明文档（`CHANGES.txt`；`encoder.py`/`__init__.py` 仅 docstring；`index.rst`），不改运行时代码、测试逻辑，不新增功能。
- **C2** 不得修改依赖（`setup.py`、`pyproject.toml` 等）。
- **C3** 不改动 C 编码器实现与测试断言（`_speedups.c`、`tests/*` 不改；unittest 仅回归验证）。
- **C4** 保持依赖与不相关行为不变。
- **C5** 本轮不重新编译；`build/` 与 `*.so` 不得提交。
- **C6** 本轮仅本地 review 与单元测试，不执行编译/部署/功能测试/AB/CD（不生成 AB/CD TODO），无需人工确认。
- **C7** 文档须与实现一致，不得虚构/夸大行为（如不得声称非有限 Decimal 可被解码为 Decimal、不得声称默认 allow_nan=True）。

## 构建与测试

- 测试（主命令）：`python3 -m unittest discover -s simplejson/tests`（保存命令文本、退出码与结果摘要到 `artifacts/dev-flow/ci-tests/unit-test/attempts/NNNN/{unittest.log.txt, unittest.exitcode.txt, report.md, meta.json}`）
- 本地 review 覆盖文档与实现一致性：核对三策略、sNaN 归一、默认 allow_nan=False、有限 Decimal str() 语义、float 无漂移、双后端一致；核对 git diff 仅文档文件、无运行时代码/测试逻辑变更
- 注意：本轮不重新编译；C 扩展 `simplejson/_speedups*.so` 已存在（先前实现已编译），unittest 直接复用；`build/` 与 `*.so` 不提交（C5）。

## 当前阶段边界

本轮仅执行说明文档变更后的本地 review 与 `python3 -m unittest discover -s simplejson/tests` 单元测试回归；不执行编译、部署、功能测试、AB/CD 验证、不生成 AB/CD TODO；无需人工确认。非 Decimal 行为、float 行为与依赖保持不变；文档与实现一致、不虚构行为。
