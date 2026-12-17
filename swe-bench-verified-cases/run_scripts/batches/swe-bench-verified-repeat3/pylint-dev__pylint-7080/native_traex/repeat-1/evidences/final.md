修复完成。

## 根因

`pylint/lint/expand_modules.py::_is_ignored_file` 直接用未规范化的路径去匹配 `ignore-paths` 正则：

- 在 Windows 上，`os.walk("src/")` 会产生混合分隔符路径，例如 `src/gen\about.py`。`ignore-paths` 编译出的正则同时包含 POSIX（`^src/gen/.*$`）和 Windows（`^src\gen\.*$`）两种形式，但混合路径两者都匹配不上，导致 `src/gen/*` 仍被检查。
- 在任意平台上，带 `./` 前缀的路径（如 `./src/gen/about.py`）也无法匹配以 `^src/gen/...` 锚定的模式。

## 修改

`pylint/lint/expand_modules.py`（1 行）：

```python
def _is_ignored_file(...):
    element = os.path.normpath(element)
    basename = os.path.basename(element)
    ...
```

规范化后，Windows 混合分隔符会统一为反斜杠（匹配 Windows 形式），`./`/重复分隔符也会被去除（匹配锚定模式），而 Linux 行为保持不变。

## 验证

- 手动复现：`pylint --recursive=y ./src/` 配 `ignore-paths = ["^src/gen/.*$"]`，修复前 `src/gen/*` 被检查，修复后被忽略；`src/`、`.`、包目录等场景均正确，未配置 ignore 时 `src/gen/*` 仍正常检查。
- 用 `ntpath` 模拟 Windows：`src/gen\about.py` 修复前不匹配、修复后匹配。
- `.swe-bench/run-tests`：122 passed, 1 skipped, 1 xfailed。
- `tests/lint tests/config`：154 passed, 5 skipped；唯一失败 `test_warn_about_old_home` 为环境只读 `/root/.pylint.d` 导致，已确认在未修改的基线上同样失败，与本次改动无关。

最终改动仅保留在 `pylint/lint/expand_modules.py`，未修改测试文件，工作区已清理。