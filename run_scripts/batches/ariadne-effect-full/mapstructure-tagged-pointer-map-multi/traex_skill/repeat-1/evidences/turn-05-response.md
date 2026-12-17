已收到。补充验收信息已记录：

- 同一结构可同时包含 `,squash` 展平的嵌入容器、带自定义标签的内部配置对象，以及不应递归展平的时间（`*time.Time`）与标量指针。
- 当前实现与已有测试已覆盖该组合场景（`TestDecode_EmbeddedPointerSquashWithNestedMapstructure_FromStructToMap_CustomTag` 覆盖 squash + 自定义标签 + `*time.Time` 保留；`TestDecodeToMap_PreservesLeafPointersAndNil` 覆盖标量指针保留）。

本轮仅确认，不做代码改动、不执行平台任务。等待后续指令。