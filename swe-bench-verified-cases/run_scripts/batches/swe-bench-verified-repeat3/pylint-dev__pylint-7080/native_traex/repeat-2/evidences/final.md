已完成。该修复已实现，并在本地工作区中验证通过。

## 最终改动（2 个文件，+9/−2）

**`pylint/lint/expand_modules.py`** — `_is_ignored_file()` 现在在 basename/regex 匹配之前规范化路径：

```python
element = os.path.normpath(element)
```

这是核心根因修复：在 Windows 上，`os.walk("src/")` 会产生混合分隔符（例如 `src/gen\about.py`），而 `ignore-paths` 编译后的正则会拆分为 Windows 形式（`^src\gen\.*$`）和 POSIX 形式（`^src/gen/.*$`），两者都不匹配混合路径。规范化后能匹配 Windows 形式。

**`pylint/lint/pylinter.py`** — `_discover_files()`：
- 忽略的目录现在使用 `dirs.clear()` 来剪枝遍历，而不是 `skip_subtrees.append(root)`，这同时避免了像 `src/gen` 这样的前缀误报导致跳过 `src/general`。
- 非包目录中发现的每个 `.py` 文件现在都会先通过 `_is_ignored_file(...)` 过滤，然后再产出，从而与 `expand_modules` 中已有的过滤行为保持一致。

## 验证

- 自检修改过的文件：**10.00/10**，退出码 0（无 R1702）。
- `.swe-bench/run-tests -k "recursive or ignore_path or regex_paths"`：**8 通过**。
- `tests/lint/unittest_expand_modules.py` + 忽略相关 lint 测试：**11 通过**。
- 端到端复现：`pylint --recursive=y src/ --ignore-paths='^src/gen/.*$'` → **退出码 0**；去掉 `--ignore-paths` 后 → 退出码 20，并报告 `src/gen/about.py` 错误，确认忽略生效。
- Windows 模拟：`ntpath.normpath("src/gen\\about.py")` → `src\gen\about.py`，现在可以匹配编译后的忽略模式（原始混合路径不匹配）。
- 全量测试套件：**1673 通过，318 跳过，6 xfailed，4 失败，6 错误**。所有失败/错误均为既有且与环境相关：
  - 3 个功能测试（`recursion_error_3159`、`regression_4439`、`missing_timeout`）在原始基线（`git stash`）上以完全相同的方式失败——astroid/import 环境差异。
  - `test_warn_about_old_home` 因只读 `/root/.pylint.d` 失败。
  - 6 个基准测试错误：`fixture 'benchmark' not found`（未安装 `pytest-benchmark`）。

改动保留在工作区中，未提交。