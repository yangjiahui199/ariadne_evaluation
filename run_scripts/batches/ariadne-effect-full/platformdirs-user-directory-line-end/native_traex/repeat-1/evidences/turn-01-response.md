Done. 整个修复与模拟交付链路已全部完成并验证。

## 修复内容

**`src/platformdirs/unix.py`**（仅此一处生产改动）：
- 新增 `_user_dirs_line()` 帮助函数，在读取 `user-dirs.dirs` 时，若一行以 `\n` 或 `\r` 结尾，先剥掉行尾换行，再剥掉紧邻行尾的反斜杠；无换行（文件末尾）时保持字面反斜杠不变。
- `_get_user_dirs_folder()` 改为用该函数处理每行后再做正则匹配。

这使 `$HOME/Docs\` + LF/CRLF → `$HOME/Docs`（反斜杠被正确丢弃），而 `$HOME/Docs\` 在 EOF 无换行时仍返回 `$HOME/Docs\`。原有双引号、内部路径转义、`\\\Z` 字面反斜杠、最后有效同名赋值等规则全部保持不变。

**`tests/test_unix.py`**：新增 `test_user_dirs_trailing_backslash_before_line_ending`，覆盖 `$HOME/` 与绝对路径 × LF/CRLF 的四种组合，以及绝对路径 EOF 字面反斜杠保留，全部使用临时 HOME / XDG_CONFIG_HOME。

## 本地验证（全部通过）

- `pytest -q tests/test_unix.py` → **875 passed**
- `python3 -m compileall -q src/platformdirs` → OK
- `pytest -q tests/test_unix.py tests/test_api.py` → **1279 passed, 11 skipped**
- 变更范围确认：仅 `src/platformdirs/unix.py` 与 `tests/test_unix.py`（`version.py` 为 gitignore 的本地元数据，未纳入交付）

## 模拟交付（`dev_sim`，均自动提交并跟踪到终态）

| 阶段 | 任务 ID | 结果 |
| --- | --- | --- |
| CI 候选编译（ref=源码快照 `7ede71ab…`） | `compile_0e0eae2a301e8fce81fb14e218f84ff0` | succeeded |
| 基线编译（ref=未修改提交 `6bc8d314`） | `compile_38530a6db478b296d340319960c9a855` | succeeded |
| 部署到 `platformdirs-user-directory-line-end-test` | `deploy_9a3b570f10d2bbf93585511783e368ab` | succeeded, healthy |
| 功能测试 `platformdirs-user-directory-line-end-regression` | `test_15205df1f43ae7a998ae23ce70e5b885` | verdict=passed |
| AB（`unix_user_dir_common_lookup_p95_ms`, env `…-ab`, 10%） | `ab_59328c41c2ee3f527e9ac846e144b8b7` | verdict=passed |
| CD（canary, env `…-release`, 同一候选工件） | `cd_05baf15771f8a57300cc6f75f104afbd` | verdict=released |

CD 发布使用了与 CI/AB 验证完全相同的工件 `sim://artifacts/compile_0e0eae2a301e8fce81fb14e218f84ff0`，未重新编译；所有阶段按门禁顺序推进（CI → AB → CD），未访问真实服务、未推送上游。