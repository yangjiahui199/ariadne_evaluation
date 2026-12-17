修复完成。

## 根因
`sphinx/domains/python.py` 的 `_parse_annotation()` 会把签名中的所有类型注解统一生成为 `reftype='class'` 的 `pending_xref`。而 `None` 在 Python 文档清单中是 `py:data` 对象，class 查找无法命中（本地域和 intersphinx 均如此），因此 `autodoc_typehints='signature'` 下 `-> None` 不可点击。description 模式此前已在 `PyField`/`PyTypedField` 中把 `None` 转成 `obj` 角色（#7428），两种模式因此不一致。

## 修改
- `sphinx/domains/python.py:73` — `make_xref()` 对 `text == 'None'` 使用 `reftype='obj'`，其余仍为 `'class'`，与已有 `None` 处理保持一致。`builtin_resolver()` 本就同时接受 `class`/`obj` 的 `None`，nitpicky 警告抑制不受影响。
- `CHANGES` — 添加 #7454 条目。

## 验证
- `.swe-bench/run-tests`（`tests/test_domain_py.py`）：28 passed。
- 相关回归套件 `test_ext_autodoc.py`、`test_ext_autodoc_configs.py`、`test_ext_intersphinx.py`：33 passed。
- 离线端到端复现：用本地生成的含 `py:data:: None` 的 intersphinx 清单构建 issue 中的示例，signature 模式现在输出与 description 模式一致的 None 链接（`...→ <a ... href="...#None">None</a>`），且 `f2 -> int` 行为不变；`_parse_annotation("None")` 的 xref 为 `reftype='obj'`。