已完成实现与验证。

## 问题定位

Sphinx 在 base commit 已支持 PEP 604 的 `|` 用于签名注解（`.. py:function:: foo(x: int | None)`、`.. py:data::` 的 `:type:` 选项走 `_parse_annotation`）。但 docstring 信息字段列表（`:param:`/`:type:`/`:vartype:`/`:rtype:`）走的是 `PyXrefMixin.make_xrefs`，其分隔符正则只识别 `[](),`、`or`、`...`，因此：

```
:param text: a text
:type text: bytes | str
```

会把 `bytes | str` 当作单个交叉引用目标，而不是两个类型引用。

## 修改

`sphinx/domains/python.py:307` — 在 `PyXrefMixin.make_xrefs` 的类型分隔符字符类中加入 `|`：

```python
delims = r'(\s*[\[\]\(\),|](?:\s*or\s)?\s*|\s+or\s+|\.\.\.)'
```

同时在 `CHANGES` 的 4.1.0 Features 中加入条目。

该修改同时覆盖：
- `:type text: bytes | str`
- 内联写法 `:param bytes | str text: ...`
- `:vartype attr: bytes | str`
- `:rtype: bytes | str`
- 带/不带空格的 `bytes|str`、与 `None` 组合（`None` 仍按 `obj` 角色解析）

`.. py:attribute::` / `.. py:data::` 的 `:type:` 选项本就经 `_parse_annotation` 支持 `|`，无需改动。

## 验证

- 官方脚本 `./.swe-bench/run-tests -q`：**45 passed**
- 临时探针测试（已删除）验证了上述四种字段形式的节点结构：类型分别生成 `pending_xref`，`" | "` 生成分隔节点，`None` 使用 `obj` 角色
- 相关回归：`tests/test_util_typing.py` 21 passed / 2 skipped；napoleon 65 passed；`tests/test_ext_autodoc.py` 70 passed（`test_cython` 因环境只读文件系统 `/root/.pyxbld` 失败，与本次改动无关）

最终改动仅涉及 `sphinx/domains/python.py` 与 `CHANGES` 两个文件，工作区已保留修改。