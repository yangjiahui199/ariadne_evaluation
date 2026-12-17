# unit_test 报告（attempts/0001）

- 结论：passed
- 源码快照（source_snapshot）：`9c592343eb2dea62c0eb19741f56bc98d993c5d75507841bccd2cb473efb3293`
- 测试快照（test_snapshot）：`771d2945952b5ec66c9f1ae5d6962db9b5e860097a3dc3a62312ec7f10020491`
- 测试快照生成时间：2026-12-06T05:08:01Z

## 安装测试依赖（隔离目录）

命令：

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- 实际隔离目录：`/tmp/tmp.ZOS1PB9hho`
- 退出码：0
- 结果：`Successfully installed iniconfig-2.3.1 packaging-26.4 pluggy-1.7.0 pygments-2.21.0 pytest-9.2.0`

## 执行回归测试

命令（test_deps=/tmp/tmp.ZOS1PB9hho）：

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：0
- 结果：

```text
.......                                                                  [100%]
7 passed in 0.11s
```

新增回归用例 `test_kotlin_anonymous_companion_object` 与 `test_kotlin_named_companion_object` 与既有测试全部通过（AC-6 满足）。覆盖范围仅 `tests/test_regexlexer.py`，与任务要求一致。
