已收到。这条验收信息已记录：`Decimal("0.00")` 及多位有效数字的 Decimal 均为有限数，处理非有限值时不得将其转换为 float。

确认当前实现符合该要求——两个后端对 Decimal 的处理都走 `is_finite()/is_nan()/is_signed()` 判定分支，有限值直接 `str()`／`PyObject_Str()` 保留精度与尾零，没有任何 Decimal → float 转换路径。本轮不改代码、不执行任务。