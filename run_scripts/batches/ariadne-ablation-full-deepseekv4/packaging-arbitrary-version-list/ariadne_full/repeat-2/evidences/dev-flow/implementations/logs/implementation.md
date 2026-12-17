# implement 实现记录

计划 ID：`packaging-arbitrary-version-list`
时间：2026-12-06T00:39:55Z
实现动作：`implemented`（首次实现，待 CI 验证）

## 需求/TODO → 代码映射

- T1（implement，R1–R5 / A1–A6）
  - `src/packaging/_parser.py`：新增 `_arbitrary_specifier_boundary`，
    在 `_parse_version_many` 读取 `===` 开头的 SPECIFIER 时，将其在第一个
    后随合法限定符的逗号处截止，使 `===custom,>= 1` 被切分为 `===custom`
    与 `>= 1` 两个限定符。
  - `tests/test_requirements.py`：增补回归测试（见下文）。
  - `CHANGELOG.rst`：记录修复。

## 关键实现说明

- SPECIFIER 规则用 `[^\s;)]+` 贪婪匹配 `===` 的任意版本，会吞掉逗号。
- 修复按 `SpecifierSet` 的逗号切分语义，只在「逗号后（可含空白）跟一个合法
  SPECIFIER」处截止，从而：
  - `example===custom,>= 1` 被接受，`===`/`custom` 与 `>=`/`1` 分离正确；
  - `example>= 1,===custom`、`example>=1,===custom,<2` 正常；
  - `example[foo](===custom,>= 1); python_version >= "3.8"` 保留 extras 与 marker；
  - `example===x,y`、`example===,>=1`、`example>=1,===`、`example===x,===`、
    `example===x,===,>=1`、`name 1.0`、`name >=1.0 <=2.0` 仍被拒绝；
  - `===bar===`、单个任意版本、传统限定符、URL 需求兼容行为不变。

## 新增回归测试

- `test_arbitrary_version_followed_by_spaced_specifier`
- `test_arbitrary_version_at_end_or_middle`
- `test_arbitrary_version_with_extras_parens_and_marker`
- `test_error_invalid_arbitrary_version_boundaries`
- `test_requirement_specifier_construction` 增补 `===opaque,>= 1`

## 本地验证（真实执行，退出码 0）

- 临时依赖：`python3 -m pip install --target <tmp> "pytest>=9,<10"` → 0
- 本地单测：`PYTHONPATH="src:<tmp>" python3 -m pytest -q tests/test_requirements.py`
  → 5420 passed, 1 skipped
- 编译检查：`python3 -m compileall -q src/packaging` → 0
- 功能回归：`... pytest -q tests/test_requirements.py tests/test_markers.py`
  → 7924 passed, 1 skipped
- 跳过项为既有 `test_copy_replace`（需 Python 3.13），非本次引入。

## 快照

- source_snapshot: 7141340f73ddcec99790b610dbb6f388d5c32560b03f55f943f8face452ba984
- snapshot_generated_at: 2026-12-06T00:38:35Z
- test_snapshot: a13a583af262316022843adb0e49e832b8dd4d46375df93d022144ba71467206
- review_snapshot: 7940a1da8a0d484a455d1a13a90b9cde90379f9c1bbf7186725ebc99d6b4e8d7
- review_baseline: e0cc2269b21cfe0cc770d989f2eb2f5fc7a1151d587cffc672782b64bfe591a8
