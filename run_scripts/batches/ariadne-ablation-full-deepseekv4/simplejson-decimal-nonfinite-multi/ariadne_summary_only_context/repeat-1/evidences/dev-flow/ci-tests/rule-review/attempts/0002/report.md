# rule_review — 本地 review 报告（attempt 0002）

- baseline: `846618cadca93299e92f67492590a20f0a06790a`（`git rev-parse HEAD`）
- reviewed_at: 2026-12-06T15:43:02Z
- scope: 仅本地静态 review，未执行部署/功能测试/AB/CD。

## 0. 本轮变化说明

source_snapshot `8956576204e0b10113cb1134bb55b53bcfd4cd8f90100d0919dc1b6b7717c526`
与上一轮一致（`simplejson/encoder.py`、`simplejson/_speedups.c` 未再变化）。
本轮唯一新增变化为 `simplejson/tests/test_decimal.py`（test_snapshot 由
`dd9a5c75…` 更新为 `f7313680…`）：新增 `_both_encoders` 辅助方法，使
`python3 -m unittest discover -s simplejson/tests` 本身即可在 C 扩展可用时
对新增用例分别跑 C 编码器与纯 Python 编码器两条路径。这是本 task 明确要求的
“unittest discover 覆盖两种编码器”的实现方式，不改变被测业务代码。

review_snapshot `4e9c6644…`（`dev_sim snapshot . --manifest` 重新计算）与基线
`35dcd71e…` 逐文件比对：无新增、无删除，changed 恰好为 allowed_paths 的 4 个文件。

## 1. 变更范围核验（allowed_paths）

`git status --short` / `git diff --stat` 显示的 tracked 改动：

```
M CHANGES.txt
M simplejson/_speedups.c
M simplejson/encoder.py
M simplejson/tests/test_decimal.py
```

工作区未跟踪项 `.ariadne/`、`.codex/`、`.trae/`、`artifacts/` 为流程/证据目录。
`dev_sim snapshot . --manifest` 与基线 manifest 比对：

- added: []
- removed: []
- changed: CHANGES.txt, simplejson/_speedups.c, simplejson/encoder.py,
  simplejson/tests/test_decimal.py

**结论：改动未超出允许文件范围；未修改依赖（setup.py/pyproject.toml）、未新增
其它源文件。**

## 2. 新增/修改测试的位置与可发现性

- 全部新增/修改测试位于 `simplejson/tests/test_decimal.py`（`simplejson/tests` 下）。
- 均为 `TestDecimal` 中以 `test_` 前缀命名的方法，可被
  `python3 -m unittest discover -s simplejson/tests` 自动发现并执行。
- `_both_encoders` 为非 `test_` 前缀辅助方法，不会被误识别为测试用例。

新增测试方法（13 项 test_decimal 全量中）：

- `test_decimal_precision` / `test_decimal_precision_nested`：有限精度与尾零。
- `test_decimal_nonfinite_allow` / `_deny` / `_ignore` / `_nested` / `_key`：
  三种 non-finite 策略（allow_nan=True / 默认 deny / ignore_nan=True）及嵌套/键。

## 3. 未引入旧用例跳过、未放松既有断言

- 既有测试方法（`test_decimal_encode`、`test_decimal_decode`、
  `test_stringify_key`、`test_decimal_roundtrip`、`test_decimal_defaults`、
  `test_decimal_reload`）未做任何修改，断言保持不变。
- 新增用例均使用 `self.assertEqual` / `self.assertRaises` 做正向/负向断言，
  未使用 `skipTest`/`@unittest.skip`/`skip_if_speedups_missing` 等跳过机制。
- `_both_encoders` 仅在 `has_speedups()` 为真时追加纯 Python 后端的一次执行，
  不跳过任何路径；C 扩展缺失时仍执行默认（纯 Python）路径，不产生跳过。
- 全量 `unittest discover` 的 skipped=30 全部来自既有用例的环境门槛
  （debug build 需要的 `sys.gettotalrefcount`、Python 3.12+/3.13+ 子解释器与
  heap type、`frozendict` 不可用），与本变更无关，且无一条来自 test_decimal。

## 4. 未依赖真实外部服务

- 新增用例仅使用标准库 `decimal`、`unittest` 与 simplejson 自身模块，无网络、
  无子进程调用外部服务、无文件系统外部依赖。符合“不依赖真实外部服务”要求。

## 5. C 编码器与纯 Python 规则一致性（复核）

与 attempt 0001 结论一致（source 未变）：有限 Decimal 走 `str()`/`PyObject_Str`；
非有限 Decimal 按 `allow_nan`/`ignore_nan` 三策略处理；sNaN 两端均先 `is_nan()`
避免符号比较触发 `InvalidOperation`；`_speedups.c` 新增
`encoder_encode_decimal`（值路径 `encoder_listencode_obj` 与键路径
`encoder_stringify_key` 均已接线），分支结构镜像既有 `encoder_encode_float`，
常量复用 `state->JSON_NaN/JSON_Infinity/JSON_NegInfinity`，引用计数无泄漏。

- 运行期接线核验（unit-test/attempts/0011/wiring_check.log，退出码 0）：

  ```
  c_make_encoder is make_encoder: True
  c_make_scanner is make_scanner: True
  c_make_encoder is not None: True
  WIRING_OK
  ```

- C 与纯 Python 双后端逐项对照（unit-test/attempts/0011/parity_check.log）：
  有限精度/尾零 + 三种 non-finite 策略 + 嵌套 + 非有限键，`mismatches: 0`。

## 结论

- 改动未超出 allowed_paths，未改依赖，未禁用 C 编码器。
- 新增测试位于 `simplejson/tests` 下、可被 `unittest discover` 发现；
  未引入旧用例跳过、未放松既有断言、未依赖真实外部服务。
- rule_review: passed（本地 review 范围）。
