变更已完成并 review。以下是本轮结果。

## 变更内容

**`src/semver/version.py`**
- `Version.__getitem__` 现在对非 slice 下标调用 `operator.index(index)`，接受任何实现 `__index__` 协议的对象；随后仍转换为 `slice(index, index+1)`，因此保留原有负索引限制（`Version index cannot be negative`）。
- 类型签名由 `Union[int, slice]` 放宽为 `Union[SupportsIndex, slice]`，并补充 `import operator` 与 `SupportsIndex` 导入。

**`tests/test_index.py`**
- 新增 `IndexProxy`（仅通过 `__index__` 暴露整数）以及 3 组用例：正索引等价性、负索引仍抛 `IndexError`、`__index__` 返回非 int 抛 `TypeError`。

**`docs/usage/access-parts-through-index.rst`**
- 补充一段说明与示例，记录对象可通过 `__index__` 协议作为下标。

## Review 结论
- 行为满足要求：`Version(...)[obj]` 使用 `obj.__index__()` 结果，与同整数下标返回一致。
- 负索引限制未放宽：`__index__` 返回负数同样命中现有 `start < 0` 检查。
- 切片路径不受影响；`is_compatible` 中 `self[:4]` 等切片用法保持原样。
- 无依赖或无关行为改动。

## 测试执行（UT）
- 命令：
  ```
  PYTHONPATH="src:/tmp/tmp.MI0iMB0pU2" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
  ```
- 退出码：`0`
- 结果：`139 passed in 0.27s`

未执行编译、部署、功能测试、AB 或 CD，符合本轮范围约束。