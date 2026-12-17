# rule_review — 变更范围与规则核验（attempt 0001）

- 时间：2026-11-27T17:28:15Z
- 基线（baseline_snapshot）：`b632fb9826d85734cb9873321fecb5a15f9ff56dc0a485a25138b4703a14c271`（`artifacts/dev-flow/worktree/baseline.json`）
- 当前（review_snapshot）：`5e0ec261c808487535d08d11a83156b97bc2c2b2b38e035098010672cfbfc30b`
- 源码（source_snapshot）：`1d8e0e242d63801432f599d40d6a8667eefe9c3a018f4fac37631594eec5a2a5`
- 测试（test_snapshot）：`55c33cc64ff4cb675a8961f7b742163fef48326794fe8f9b99b230a9b0f88e78`

## 差异结论

review 范围（`.`，排除产物/运行状态/生成物，见 scope.json）相对 baseline 逐文件 SHA-256 比对：

- 新增：无
- 删除：无
- 修改：`src/humanize/time.py`、`tests/test_time.py`

仅这两个文件发生内容变化，无新增/删除文件。

## 逐条规则核验

| 约束 | 结论 | 依据 |
| --- | --- | --- |
| C1 生产代码仅改 src/humanize/time.py | 通过 | 修改文件仅 time.py（10+/5-） |
| C2 回归仅增补 tests/test_time.py | 通过 | test_time.py 34+/0-，纯新增 |
| C3 不改其他格式化模块/语言目录 | 通过 | filesize.py/i18n.py/lists.py/number.py/__init__.py/py.typed/locale/ 均未变 |
| C4 不改构建与依赖定义 | 通过 | pyproject.toml/tox.ini/requirements-mypy.txt/mkdocs.yml/.github/docs/scripts 均未变 |
| C5 不删除/削弱测试 | 通过 | tests/test_time.py 仅新增；`test_naturaldelta_too_large_value_raises` 仍在第 159 行 |
| C7 不扩大 datetime 合法范围 | 通过 | time.py 仅 `abs(delta)` 与 try/except OverflowError 兜底，未引入更宽日期类型 |

## 差异详情

`src/humanize/time.py`：
- `_abs_timedelta` 由 `now - (now + delta)` 改为 `abs(delta)`，避免构造越界中间 datetime。
- `_date_and_delta` 的 timedelta 分支对 `now - value` 加 try/except OverflowError 兜底，溢出时用 datetime.max/min 保持 tense 方向，不扩大合法范围。

`tests/test_time.py`：
- 新增 `test_naturaltime_datetime_max_is_readable_future`（A1）
- 新增 `test_naturaltime_huge_timedelta_preserves_direction`（A2）
- 新增 `test_precisedelta_large_timedelta_no_overflow`（±800000、±300000 天，A3）

## 判定

**passed** — 变更范围与规则约束全部满足。
