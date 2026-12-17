# unit_test — 本地真实单测

## 命令
```
python3 -m pip install --target /data00/tmp/click-ci-deps . "pytest>=8,<10"  # click-8.6.0.dev0 + pytest-9.2.0
PYTHONPATH="src:/data00/tmp/click-ci-deps" python3 -m pytest -q
```

## 结果
2253 passed, 24 skipped, 31000 deselected, 1 xfailed in 8.39s（退出码 0）

## 覆盖率口径
task/plan 未给定覆盖率阈值；隔离安装命令未包含 coverage/pytest-cov，未编造覆盖率达标。

## 补充本地命令
- python3 -m compileall -q src/click -> 退出码 0
- PYTHONPATH="src:/data00/tmp/click-ci-deps" python3 -m pytest -q tests/test_arguments.py tests/test_options.py tests/test_deprecations.py tests/test_shell_completion.py tests/test_formatting.py -> 1057 passed（退出码 0）
