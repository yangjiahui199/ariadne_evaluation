# Local Verification (implement)

Date: 2026-11-27T12:55:34Z (final candidate)

- 依赖安装（隔离）：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" . "pytest>=8,<10"` → 成功（click-8.6.0.dev0 wheel + pytest 9.2.0）。
- 全量单测：`PYTHONPATH="src:$test_deps" python3 -m pytest -q` → **2265 passed, 24 skipped, 31000 deselected, 1 xfailed**（退出码 0；`addopts = -m 'not stress'` 去选高迭代 stress 测试）。
- 编译检查：`python3 -m compileall -q src/click` → 退出码 0。
- 功能回归：`PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_arguments.py tests/test_options.py tests/test_deprecations.py tests/test_shell_completion.py tests/test_formatting.py` → **1069 passed**（退出码 0）。

新增/更新的测试覆盖：Option.spec（前缀最长/同长取先声明/双旗标正拼写/显式名不参与/无主声明回退 name）、Argument.spec（metavar/大写名/裸规格无标记）、Argument.get_help_spec==make_metavar==help record 左栏、human_readable_name 访问弃用且等于 spec、子类覆盖 human_readable_name 定义期弃用、未覆盖子类无警告、弃用提示用 spec（含短别名调用场景）。

变更范围（git diff --name-only）：src/click/core.py、docs/parameters.md、docs/upgrade-guides.md、CHANGES.md、tests/test_arguments.py、tests/test_options.py、tests/test_deprecations.py —— 全部落在 plan.json constraints.allowed_dirs 内。
