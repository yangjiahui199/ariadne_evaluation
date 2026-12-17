修复完成。改动位于 `xarray/core/merge.py:812-816`：

```python
    from .dataarray import DataArray

    if isinstance(other, DataArray):
        other = other.to_dataset()
```

**原因**：顶层 `xr.merge()` 会先把 `DataArray` 通过 `to_dataset()` 转成 `Dataset`，而 `Dataset.merge()` 走的是 `dataset_merge_method()`，它直接假定 `other` 是 Dataset/映射（使用 `set(other)`、`other.items()`），因此对 `DataArray` 抛出 `AttributeError: 'DataArray' object has no attribute 'items'`。现在在方法内部先做同样的转换，`overwrite_vars` 的判断（`set(other)`）也能正确拿到变量名。

**验证结果**：
- 复现脚本：`ds.merge(da)` 与 `xr.merge([ds, da])` 结果一致；带维度/坐标的 DataArray、`overwrite_vars` 均正常。
- 冲突变量仍按 `compat` 抛 `MergeError`；未命名 DataArray 抛 `ValueError`（与顶层 `merge` 行为一致）。
- `.swe-bench/run-tests`：`test_merge.py` 21 项全部通过。
- `test_dataset.py`：846 通过，6 个失败均为环境中 cftime/pandas 版本不兼容（`'CFTimeIndex' object has no attribute '_cache'`），与本次改动无关；`test_dataarray.py` 654 项全部通过。

未修改测试文件，最终改动保留在工作区。