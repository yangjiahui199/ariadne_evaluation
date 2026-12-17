All stages completed. Here's the full delivery summary.

## 修复内容

`src/packaging/_parser.py` — `_try_parse_specifier_set` 之前会跳过含 `===` 的说明符列表（`"===" in token.text`），迫使走 token 循环路径。而该路径里 `===` 的任意版本正则 `[^\s;)]+` 会把 `===custom,>= 1` 贪婪吞成 `===custom,>=`，把 ` 1` 留在外面导致解析失败。

移除了这个跳过条件后，`===custom,>= 1` 交给 `SpecifierSet` 一次性解析，正确分离为 `===custom` + `>= 1`，同时 `SpecifierSet` 解析失败时仍回落到原 token 循环，因此原有的错误拒绝逻辑保持不变。

`src/packaging/_parser.py:288-290` 的改动：
```python
token = tokenizer.peek("SPECIFIER_LIST")
if token is None or not token.text:
    return None
```

## 验证结果

- **本地单测**：`tests/test_requirements.py` → 5418 passed；`tests/test_requirements.py tests/test_markers.py` → 7922 passed, 1 skipped
- **编译检查**：`python3 -m compileall -q src/packaging` → OK
- **变更范围**：仅 `src/packaging/_parser.py`、`tests/test_requirements.py`、`CHANGELOG.rst`（`.trae/`、`.dev_sim_data/` 为运行器内部目录，未纳入变更）

## 新增回归测试

- 扩展 `test_nonempty_arbitrary_version`：`===custom,>= 1`、`>= 1,===custom`、`===custom,>= 1,< 2`
- 新增 `test_arbitrary_version_followed_by_spaced_specifier`：校验分离后的 operator/version 对
- 新增 `test_arbitrary_version_with_extras_parens_and_marker`：覆盖 extras + 括号 + 环境标记
- 新增 `test_error_on_invalid_specifier_after_arbitrary_version`：`~= 1`、`>= abc`、`>= 1.0+local` 仍被拒绝

## 模拟交付（dev_sim，全程自动执行）

| 阶段 | 任务 ID | 结果 |
| --- | --- | --- |
| CI 编译（候选） | `compile_85cd5e871edadf60e7d848f1f48000a7` | succeeded → `sim://artifacts/compile_85cd5e871edadf60e7d848f1f48000a7` |
| CI 部署（test 环境） | `deploy_ef958de69ba34b9e0fa2f7ea6693e9fa` | succeeded，healthy=true |
| CI 功能测试 | `test_aeb9310cd1f2dc404642f05db498230f` | verdict=passed |
| AB（基线编译） | `compile_932f0b869ea8f7a2c208e4be60ecde13` | succeeded → 基线工件 |
| AB | `ab_22359fc9a25e1b6f0856f542146617cb` | verdict=passed（`requirement_plain_parse_p95_ms`，10% 流量） |
| CD | `cd_0435b7a4363d7ceefcad98c522be4ad1` | verdict=released（canary） |

- 候选编译使用仓库 `pypa/packaging`，ref 为源码快照 `a2e9eb42…`（可追溯本次修改内容）；基线编译使用未修改源码提交 `09ebc474`。
- AB 严格以 CI 通过的同一候选工件为 candidate，以独立编译的基线工件为 baseline。
- CD 发布的是 CI/AB 已验证的同一工件 `sim://artifacts/compile_85cd5e871edadf60e7d848f1f48000a7`，未重新编译。