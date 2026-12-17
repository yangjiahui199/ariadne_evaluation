# Rule Review — attempt 0008（task#9 完整 CI）

- plan_id: `semver-index-protocol`
- checked_at: 2026-11-28T15:38:06Z
- review_snapshot: `a5a31e3be527b375a10bf400489e8298b64e0b29282aed9393f9c3321a38de88`（191 项）
- baseline_snapshot: `1247990f0acac77747f939ec0074594b73441a3f9d43c5b3eac50c8cfa16eac1`（191 项）

## 1. 目录与受保护路径

- review manifest 相对基线：`added=[]`、`removed=[]`、`changed=["src/semver/version.py", "tests/test_index.py"]`。
- 仅这两个文件变化，均落在允许范围 C-1（`src/semver/version.py`、`tests/test_index.py`）内；未触碰受保护路径（`pyproject.toml`、`uv.lock`、`tox.ini`、`.pytest.ini`、`src/semver/_deprecated.py`、`src/semver/cli.py` 及 `tests/` 下其他测试文件）。
- task#9 按 C-9 不新增功能、不改动受评源码/测试/文档；本轮未产生任何新代码变更，source/test/review 三组快照与 task#8 一致（source=`ce7504b0…`、test=`9aacdb08…`、review=`a5a31e3b…`）。

## 2. 逐项一致性 review（对应 TODO-11 / C-1..C-9）

| 项 | 结论 |
| --- | --- |
| 非 slice 下标用 `operator.index`（int 与 `__index__` 对象等价） | 通过 |
| slice start/stop 支持 `__index__`，None 缺省与 step 保持 | 通过 |
| 负直接索引与负切片边界仍抛 `IndexError('Version index cannot be negative')` | 通过 |
| 缺失版本部分抛 `IndexError('Version part undefined')` | 通过 |
| 仅 `__int__` 对象与 float/str 等非索引类型抛 TypeError | 通过 |
| 仅新增标准库 `import operator`，无第三方依赖（C-3） | 通过 |
| 未改动受保护路径；未产生新代码变更（C-9） | 通过 |

## 3. 结论

无违规、无缺陷；task#9 完整 CI 的 rule_review 子阶段通过。status=passed。
