本轮完成。

## 实际变更

`src/semver/version.py`
- `__getitem__` 的切片分支：当 `start`/`stop` 不为 `None` 时用 `operator.index()` 转成整数，`step` 原样保留，重建 `slice(start, stop, index.step)`；非切片分支仍走 `operator.index(index)` 后构造单元素切片。
- 负索引检查保持原语义（`start`/`stop` 为负仍抛 `IndexError("Version index cannot be negative")`）。
- docstring 补充说明：切片 `start`/`stop` 也接受实现 `__index__` 的对象。

`tests/test_index.py`
- 新增 `test_version_info_should_be_accessed_with_slice_index_protocol`：覆盖切片起止实现 `__index__`、缺省起止（`slice(Indexable(3))`、`slice(None, Indexable(5), 2)`）、步长保留（含负步长 `slice(Indexable(5), Indexable(0), -2)`）、单元素标量返回（`slice(Indexable(1), Indexable(2))` → `2`）。
- 新增 `test_version_info_should_throw_index_error_when_negative_slice_index_protocol`：负起止仍抛负索引错误。

未改依赖、未改无关行为；未加 changelog 文件（docstring 已作索引文档说明）。

## 本地 review 结论

- 切片步长原样保留（`index.step` 不做 `__index__` 转换），符合要求。
- `None` 起止保持缺省语义，不触发 `operator.index`。
- 单元素返回规则由原有 `len(part) == 1` 分支保持不变。
- 负起止在 `operator.index` 之后统一由现有检查拦截，行为一致。

## UT 结果

命令：
```
PYTHONPATH="src:/tmp/tmp.SNsnMzq414" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
- 退出码：`0`
- 结果：`152 passed in 0.19s`

只做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。