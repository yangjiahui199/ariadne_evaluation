本轮完成。

## 实际变更

`src/semver/version.py`
- 引入 `import operator`。
- `Version.__getitem__` 中，将原来仅识别 `int` 的 `isinstance(index, int)` 改为：非 `slice` 时用 `operator.index(index)` 调用 `__index__` 得到整数，再构造等价切片；负索引限制保持不变（对切片 `start`/`stop` 为负仍抛 `IndexError("Version index cannot be negative")`）。
- 更新了 docstring，说明支持 `__index__` 协议对象。

`tests/test_index.py`
- 新增 `Indexable` 辅助类（实现 `__index__`）。
- 新增 `test_version_info_should_be_accessed_with_index_protocol`：`Version(...)[Indexable(n)]` 与同整数下标返回一致。
- 新增 `test_version_info_should_throw_index_error_when_negative_index_protocol`：负 `__index__` 仍抛负索引错误。

未改依赖、未改无关行为，也未加 changelog 文件（docstring 已作为索引文档说明）。

## 本地 review 结论

- 逻辑正确：`operator.index` 仅调用 `__index__`，返回 int；随后 `slice(index, index + 1)` 保持原 int 路径语义，负值由现有检查拦截。
- 无新增回归：`cast` 仍被 `__getitem__` 末尾使用，`isinstance(index, slice)` 分支不再需要，移除后行为一致。

## UT 结果

命令：
```
PYTHONPATH="src:/tmp/tmp.JY4DoIw1xb" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
- 退出码：`0`
- 结果：`140 passed in 0.28s`

只做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。