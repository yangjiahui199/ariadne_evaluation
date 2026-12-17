已收到补充验收信息：

- 两行三列数据（左）与两行一列数据（右）按列拼接后结果仍为两行（高 2、宽 4）；
- 左右侧列顺序保持（左 3 列在前、右 1 列在后）；
- 原输入不被就地修改。

这与现有实现和已通过 UT 的 `test_column_stacking_no_headers` / `test_column_stacking_no_headers_preserves_order_and_inputs` 一致。本轮不修改代码、不执行任务。