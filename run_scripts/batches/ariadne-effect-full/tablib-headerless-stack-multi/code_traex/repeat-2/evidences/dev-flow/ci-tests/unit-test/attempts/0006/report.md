# unit_test — task#8 复核累计交付（-k stack）

## 结论：passed

命令退出码 0，`9 passed, 156 deselected in 0.21s`。

## 命令

```bash
PYTHONPATH="src:/tmp/tmp.KXisGmC74W" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

- 测试依赖隔离安装于 `/tmp/tmp.KXisGmC74W`：pytest 9.2.0、xlrd 2.0.2、odfpy 1.4.1（import 名 `odf`）、openpyxl 3.1.5。
- `-o addopts=` 关闭 pytest.ini 的 `--cov` 等附加参数，只跑 `-k stack` 命中的用例。
- Python 3.11.2，`src` 为工作区候选源码。

## 被选中的 9 个 stack 用例（函数名均含 `stack`）

1. `test_column_stacking`（双有表头，既有用例）
2. `test_column_stacking_without_headers`（双无表头，REQ-1）
3. `test_column_stacking_preserves_order_types_and_inputs`（有表头、不同宽度、顺序/类型/输入不变，REQ-2）
4. `test_column_stacking_without_headers_preserves_order_types`（无表头、不同宽度、顺序/类型/输入不变，REQ-2/AC-16）
5. `test_column_stacking_with_headers_keeps_header_concat`（双有表头沿用表头拼接，REQ-3）
6. `test_column_stacking_mixed_headers_raises_headers_needed`（一侧有表头抛 HeadersNeeded，双向）
7. `test_column_stacking_height_mismatch_raises_invalid_dimensions`（行数不匹配抛 InvalidDimensions，有/无表头两分支）
8. `test_row_stacking`（行拼接，既有用例）
9. `test_stack_rejects_non_dataset`（非 Dataset 抛 TypeError）

四类回归（双无表头、多列顺序、输入不可变、不兼容输入）均有对应用例且函数名含 `stack`，无 skip/skipif/xfail，未放松既有断言，未使用真实外部服务。

## 与 task#8 复核的关系

本轮（task#8）为复核累计交付，无代码变更（快照与 task#7 一致）。执行同一 `-k stack` UT（9 个用例全部通过、退出码 0）确认已完成的 stack_cols 改动、边界、回归测试与说明一致、REQ-1..REQ-5 行为不变，满足 AC-20/AC-25（复用 REQ-4 的 review+UT 核验方式）。仅 review 与 UT，未执行编译/部署/功能测试/AB/CD（AC-21）。

## 原始证据

- `pytest.out`：命令与完整 stdout。
- `exit_code.txt`：`0`。
