已完成全部阶段，报告如下。

## 修复内容

**生产改动仅 `src/platformdirs/unix.py`**：在 `_get_user_dirs_folder` 中保留原始行尾信息，当无引号赋值行以 `反斜杠+LF` 或 `反斜杠+CRLF` 结尾时，把该反斜杠作为行续接转义剥掉，不再混入目录名；反斜杠后直接到文件末尾（无换行）时保持原有字面反斜杠处理。

```python
for line in stream:
    content = line.removesuffix("\n").removesuffix("\r")
    if line.endswith(("\\\n", "\\\r\n")):
        # A backslash right before the line ending escapes it, so it is not part of the path.
        content = content.removesuffix("\\")
    if (entry := _USER_DIRS_LINE.match(content)) and entry["key"] == key:
        folder = _resolve_user_dirs_value(entry) or folder
```

**测试仅增补 `tests/test_unix.py`**：新增无引号绝对路径的尾反斜杠 LF/CRLF/EOF 用例、`$HOME/` 前缀 CRLF 用例、以及「反斜杠换行后不吞下一项」用例。

## 验证结果

| 阶段 | 结果 |
| --- | --- |
| 规则检查 | 仅 `src/platformdirs/unix.py`、`tests/test_unix.py` 变更，未触碰受保护路径 |
| 本地单测 | `875 passed`（exit 0） |
| 本地编译 | `compileall` OK（exit 0） |
| 功能回归 | `1279 passed, 11 skipped`（exit 0） |
| CI 编译 | `compile_434444fdabde32a8ff247133e4f90d17` → 工件 `sim://artifacts/compile_434444fdabde32a8ff247133e4f90d17` |
| 测试部署 | `deploy_d74ba103f31edaf06ff07dea1ccca27f`，`healthy=true`（env `platformdirs-user-directory-line-end-test`） |
| 功能测试 | `test_41808b7b66e144d2821daa0fa27a6120`，`verdict=passed` |
| AB | `ab_7a6a50b91e56ee52e58f6b1aca271e4c`，基线 vs 候选，`verdict=passed`（指标 `unix_user_dir_common_lookup_p95_ms`，流量 10%） |
| CD | `cd_9d2ee1992b2f2c67e8343a2eadf4efa3`，同一候选工件，`verdict=released`（canary，env `platformdirs-user-directory-line-end-release`） |

## 说明

- **基线**：在改动前用 `dev_sim snapshot src tests` 记录未修改源码快照 `a6a50f1e…`，独立编译出基线工件 `sim://artifacts/compile_7f63559a…`，与候选工件不同。
- **候选工件**：CI 编译、AB 候选、CD 发布全程复用同一工件 `sim://artifacts/compile_434444fdabde32a8ff247133e4f90d17`，未重新编译。
- **无失败需恢复**：所有平台任务一次通过，未发生可恢复失败；AB/CD 报告仅以 CLI 返回的 `verdict` 为证据，未编造指标数值或灰度比例。
- `src/platformdirs/version.py` 为本地生成的版本元数据（已由 `.gitignore` 忽略，未纳入交付）。

## 证据位置

- `artifacts/dev-flow/prepare/installation.json`
- `artifacts/dev-flow/requirement-plans/plan.json`
- `artifacts/dev-flow/implementations/implementation.json`
- `artifacts/dev-flow/worktree/baseline.json`
- `artifacts/dev-flow/ci-tests/ci.json`（含子阶段与 CLI 参数）
- `artifacts/dev-flow/experiments/ab.json`、`experiments/attempts/baseline_compile.json`
- `artifacts/dev-flow/releases/release.json`