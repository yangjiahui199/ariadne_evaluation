# unit_test — 单元测试执行记录（第 5 轮，docs-only 文档变更后回归，ci_test 本轮）

## 结论

**passed** — 主命令退出码 `0`，`Ran 228 tests`，`OK (skipped=30)`。

## 主命令（任务要求）

- 命令文本：`python3 -m unittest discover -s simplejson/tests`
- 退出码：`0`（记录于 `unittest.exitcode.txt`）
- 结果摘要：`Ran 228 tests in 0.516s` → `OK (skipped=30)`（30 个 skip 为环境/版本相关既有跳过项，与本次文档变更无关）

完整原始输出：`unit-test/attempts/0005/unittest.log.txt`。

## 聚焦 Decimal 用例

- 命令文本：`python3 -m unittest simplejson.tests.test_decimal -v`
- 退出码：`0`，`Ran 14 tests`，`OK`（原始输出 `test_decimal.log.txt`）

既有 `test_decimal_*` 与先前实现轮新增的非有限/有限/双路径用例（`test_decimal_nan_allow/deny/ignore/key/nested`、`test_decimal_precision`、`test_decimal_trailing_zero`、`test_float_no_drift` 等）全部通过，文档变更未破坏任何用例。

## 环境与接线

- CPython 3.11.2
- C 扩展已存在并接线：`simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`
- `c_make_encoder is make_encoder == True`、`c_make_scanner is make_scanner == True`（C 路径未被禁用）

## 约束核对（本轮为仅文档变更）

- 变更仅限说明文档（CHANGES.txt、encoder.py/__init__.py docstring、index.rst），本轮未改任何运行时代码、`simplejson/_speedups.c`、`simplejson/tests/*`。
- 未跳过旧用例、未放松既有断言、无真实外部服务。
- 本轮不执行编译/部署/功能测试/AB/CD（范围外，约束 C6）；C 扩展已存在并接线，测试直接复用。
