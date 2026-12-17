# rule_review 报告（本轮收尾 review，turn 6 仅改 simplejson/tests/test_decimal.py）

- 时间（UTC）：2026-11-28T14:32:12Z
- git 基线：b5009f6（implement 前基线）
- 本轮（turn 6）实际变更：仅 `simplejson/tests/test_decimal.py`（`encoder.py`、`_speedups.c` 为本批更早轮次实现，本轮未改动，source_snapshot 保持 8e6b41 不变）
- 对照方式：当前工作区实际 `git diff`

## 1. 范围与门禁检查

| 检查项 | 结果 | 说明 |
| --- | --- | --- |
| 本轮仅测试文件 | 通过 | changes.jsonl 14:19:13Z 记录本轮 files=["simplejson/tests/test_decimal.py"]；`git diff --name-only` 三文件为累计变更（encoder.py/_speedups.c 属早前实现轮次），本轮 source_snapshot 未变（8e6b41…） |
| 累计改动是否限于允许文件 | 通过 | `git diff --name-only` 仅 `simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py` |
| 依赖是否改动 | 通过 | 无 `setup.py`/`pyproject.toml`/`MANIFEST.in`/依赖清单改动；仅用 stdlib `decimal` |
| C 编码器是否禁用 | 通过（未禁用） | wiring 检查 `c_make_encoder is make_encoder`、`c_make_scanner is make_scanner` 均 True；测试内 `_toggle_speedups(False)` 均在 `finally` 恢复 |
| C 扩展是否可用 | 通过 | 本地 `python3 setup.py build_ext --inplace` 退出码 0；wiring 检查通过；C 路径 UT 实际执行 |
| 是否跳过旧用例 | 通过（未跳过） | 原 6 个方法（encode/decode/stringify_key/roundtrip/defaults/reload）均保留并执行；测试内 `continue` 仅针对 `Decimal('sNaN')` 不可哈希（无法作为 dict key，合法数据排除，非跳过旧用例）；未新增 `skipTest`/`@skip` |
| 是否放松断言 | 通过（未放松） | 新增断言为精确 `assertEqual`（规范 token/尾零/null）与 `assertRaises(ValueError)`；既有断言未改 |
| 是否使用真实外部服务 | 通过（未使用） | 仅 stdlib `decimal`/`unittest`/`simplejson`，无网络/外部服务 |

## 2. 本轮 diff review（simplejson/tests/test_decimal.py）

- `NUMS` 由 `("1.0","10.00","1.1","1234567890.1234567890","500")` 扩展为含 `"1.2300"`、`"0.00"`（`"0.00"` 为本轮新增；`"1.2300"` 为早前轮次）。`test_decimal_encode`/`test_decimal_decode`/`test_stringify_key`/`test_decimal_roundtrip` 自动覆盖 `0.00`，且断言均为 `str(d)` 精确相等（不先转 float，`str(Decimal('0.00'))=='0.00'`）。
- `test_decimal_backend_consistency` 扩展：
  - 有限 Decimal（`map(Decimal, self.NUMS)`，含尾零 `0.00`/`1.2300`）在顶层 / 列表 `[d]` / 字典值 `{'v': d}` / 字典键 `{d: 1}` 下 C 与纯 Python 逐字节一致；
  - 非有限 Decimal（NaN/sNaN/Infinity/-Infinity）在 `allow_nan=True`、`ignore_nan=True` 两策略下覆盖顶层 / 列表 / 字典值 / 字典键（sNaN 键不可哈希，合法排除），另以 `check_deny` 覆盖默认 `allow_nan=False`（第三策略）双后端均抛 ValueError；
  - 普通 float（1.5/2.0/0.0/-3.25 与非有限 inf/-inf/nan）纳入一致性对比；
  - 双后端通过 `simplejson._toggle_speedups(False)`（`finally` 恢复）实现，C 路径 `c_res` 与纯 Python 路径 `py_res` 逐字节比较。
- 三策略口径：S1 `allow_nan=False` 抛 ValueError（sNaN 不触发 decimal.InvalidOperation）；S2 `ignore_nan=True` → null（覆盖 allow_nan）；S3 `allow_nan=True` → NaN/Infinity/-Infinity（sNaN→NaN）。

## 3. 验收点核验

- AC-3（有限 Decimal 精度/尾零，含 `0.00`）：`str(Decimal('0.00'))=='0.00'`，双后端一致，未先转 float。
- AC-5（float 无漂移）：`floatstr`/`encoder_encode_float` 未触碰，`test_decimal_float_no_drift` 覆盖有限与非有限 float。
- AC-6/AC-7（双后端一致且可发现）：`test_decimal_backend_consistency` 覆盖有限/非有限 Decimal 与普通 float 三策略×四类；位于 `simplejson/tests`、`test_` 前缀，`python3 -m unittest discover -s simplejson/tests` 实际发现并执行（C 与纯 Python 均在命令内覆盖）。

## 4. 快照（沿用 implement 步骤 14:19:13Z，本轮未改受控文件）

- source_snapshot：`8e6b41c72f56a67a2380f56c83f91e809394bd75f00f01198cd37e444a55102e`（未变）
- test_snapshot：`9c5769cf5e6bae22518eaf688ee1cb207f0e403baa738d9fbda3384e639d450c`（本轮 test_decimal.py）
- review_snapshot：`50a615cece786938d9615ed87b9802837637e39be2e4406d65ed0ffa09e7efb8`
- baseline_snapshot：`35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`（`artifacts/dev-flow/worktree/baseline.json`）
