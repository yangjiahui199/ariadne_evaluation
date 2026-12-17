# 更新用户可见的说明

在 `CHANGES.txt` 或对应编码参数说明 补充 `simplejson.dumps Decimal serialization` 的新行为、边界和兼容例子。写清有限 Decimal 精度无变化，NaN/sNaN/Infinity 下 allow_nan 及 ignore_nan 的行为。 只更新相关说明，不新增其他功能。

完成本轮后，对实际变更做本地 review，执行 `python3 -m unittest discover -s simplejson/tests`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
