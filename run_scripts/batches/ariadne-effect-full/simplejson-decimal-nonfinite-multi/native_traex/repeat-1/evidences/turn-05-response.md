已收到并记录。

确认点：`Decimal("0.00")` 以及带多位有效数字的 `Decimal` 都是有限数，处理非有限值时**不得**先转成 `float`。当前实现已满足该约束——

- 纯 Python `decimalstr`：有限值走 `str(o)`，非有限值用 `is_nan()/is_infinite()/is_signed()` 判断，全程不涉及 `float()` 转换。
- C `encoder_encode_decimal`：有限值走 `PyObject_Str(obj)`，非有限值用 `is_nan()/is_infinite()/is_signed()` 判断，同样不经过 `PyFloat`。

即精度与尾零（如 `0.00`、多位有效数字）由 `str()` 原样保留，非有限判定不引入 float 中间量。

本轮不做代码改动，不执行平台任务，确认收到即结束。