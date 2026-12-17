# rule_review — 真实差异检查

## 变更文件（git diff --name-only）
仅 7 个允许文件：
- src/click/core.py
- docs/parameters.md
- docs/upgrade-guides.md
- CHANGES.md
- tests/test_arguments.py
- tests/test_options.py
- tests/test_deprecations.py

## 检查项
- 允许目录：全部落在 production_scope / allowed_docs / allowed_tests 内。通过。
- 禁止文件：context-replay/、pyproject.toml、uv.lock 均未改动（git diff 为空）。通过。
- 未关闭/压制警告：新增测试未引入 simplefilter("ignore") 或 filterwarnings 忽略；`import warnings` 保持方法内局部导入（core.py __init_subclass__ 与 human_readable_name 属性内部），兼容 tests/test_imports.py 导入白名单。通过。
- 未删除既有用例：test 文件 diff 仅新增用例并更新一处断言（test_deprecated_warning 期望规范旗标）。通过。
- 未改构建/依赖定义：pyproject.toml、uv.lock 未改动。通过。

## 结论
无违规。review 快照 5e964353...（257 项）相对基线 8990adb...（257 项）仅在 7 个允许文件内容上变化。
