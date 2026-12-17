修复完成。问题根因在于 `Legend.__init__` 只接受 `Figure` 作为非 Axes 父对象，而 `SubFigure` 继承自 `FigureBase` 而非 `Figure`，因此 `subfig.legend()` 抛出 `TypeError`。

## 修改内容

仅修改 `lib/matplotlib/legend.py`：

1. 局部导入由 `Figure` 改为 `FigureBase`（仍保持函数内导入以避免循环依赖）
2. 父对象校验由 `isinstance(parent, Figure)` 改为 `isinstance(parent, FigureBase)`，同时覆盖 `Figure` 和 `SubFigure`
3. 更新 `parent` 参数文档，并在错误信息中注明 `FigureBase`

```diff
-        from matplotlib.figure import Figure
+        from matplotlib.figure import FigureBase
...
-        elif isinstance(parent, Figure):
+        elif isinstance(parent, FigureBase):
             self.isaxes = False
             self.set_figure(parent)
         else:
-            raise TypeError("Legend needs either Axes or Figure as parent")
+            raise TypeError(
+                "Legend needs either Axes or FigureBase as parent")
```

`FigureBase.legend` 本身已使用 `self.axes`（SubFigure 中只含本地 Axes）和 `self.transSubfigure`，因此每个 SubFigure 的图例能正确按子图区域定位与绘制，无需其他改动。

## 验证

- 复现原 issue 代码：`subfig.legend()` 成功创建图例并挂载到 `subfig.legends`
- 双 SubFigure 场景：各自图例分别定位在对应子图内，且只收集本子图 Axes 的 handles
- 嵌套 SubFigure、图例 `remove()`、`bbox_inches='tight'` 保存、非法父对象报错均正常
- `.swe-bench/run-tests`：`test_legend.py` 79 passed, 19 skipped
- `test_figure.py`（含全部 subfigure 测试）：88 passed, 13 skipped

未修改任何测试文件，最终改动仅保留在 `lib/matplotlib/legend.py`。