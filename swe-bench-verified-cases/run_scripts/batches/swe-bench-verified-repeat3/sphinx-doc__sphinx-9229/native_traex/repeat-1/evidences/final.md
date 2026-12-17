修复已完成，最终只修改了源码文件 `sphinx/ext/autodoc/__init__.py`。

## 根因

`ClassDocumenter` 在文档化“类别名”（如 `Alias = Foo`、以及 Python 3.6 下被当作类的 typing 别名）时有两个问题：

1. `get_real_modname()` 返回被别名目标的 `__module__`（例如 `typing`、`builtins`），导致 `ModuleAnalyzer` 去错误的模块查找属性文档，别名自身的 docstring 找不到，只剩 `alias of ...`。这正是 issue 中“3 个别名只有 1 个显示 docstring”的不一致来源。
2. 别名自身 docstring 若被找到，会经 `Documenter.process_doc()` 触发 `autodoc-process-docstring` 事件，违反 #8566 确立的“类别名不应触发该事件”的约定。

## 修改内容（sphinx/ext/autodoc/__init__.py:1676）

- 新增 `ClassDocumenter.get_real_modname()`：当 `doc_as_attr` 为真（即作为别名文档化）时返回 `self.modname`，让 analyzer 在别名所在的模块中查找属性文档。
- 新增 `ClassDocumenter.process_doc()`：`doc_as_attr` 为真时直接输出 docstring 行、不发出 `autodoc-process-docstring` 事件；普通类行为不变。

这样别名 docstring 会被显示（在 `alias of ...` 之前），同时保持 #8566 的事件语义。

## 验证

- `.swe-bench/run-tests`：13 passed。
- 全部 `tests/test_ext_autodoc*.py`：162 passed，1 failed（`test_cython`，经回退源码确认在 base 提交同样失败，属于环境里 Cython 版本的既有问题，与本次修改无关）。
- `tests/test_ext_autosummary.py` + `tests/test_pycode.py`：44 passed。
- 临时探针（已删除，测试文件保持原样以免干扰评测补丁）：
  - `Alias = Foo` + 下一行 docstring，且注册会抛异常的 `autodoc-process-docstring` 处理器 → base 失败（事件被触发），修复后通过，输出为 docstring + 空行 + `alias of ...`。
  - 导入/内建类别名 `ImportedAlias = dict` + docstring → base 因 analyzer 指向 `builtins` 而丢失 docstring，修复后正确显示。

最终 `git status` 仅有 `sphinx/ext/autodoc/__init__.py` 一处修改。