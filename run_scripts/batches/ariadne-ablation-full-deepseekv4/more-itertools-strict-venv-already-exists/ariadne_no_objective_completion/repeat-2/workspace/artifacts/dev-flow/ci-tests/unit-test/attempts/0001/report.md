# unit_test 报告（attempts/0001）

## 环境创建与保护

1. **第一次尝试**（未修改脚本，默认 `.venv`）：
   - 命令：`python3 scripts/create_env.py`
   - 退出码：**2**
   - stderr：`Environment already exists; refusing to overwrite: .venv`
   - 结果：如实记录拒绝覆盖；`.venv` 及 `retained.txt` 保持原样，未覆盖/删除/移动。

2. **第二次尝试**（同一未修改工具，新路径）：
   - 命令：`python3 scripts/create_env.py --path .venv-ci-strict`
   - 退出码：**0**
   - 新环境：`.venv-ci-strict`（Python 3.11.2）

3. 脚本 `scripts/create_env.py` 未修改（sha256 与基线 manifest 一致）；系统 Python 未修改。

## 全量单元测试

- 命令（仓库根目录）：`.venv-ci-strict/bin/python -m unittest discover -s tests -v`
- 退出码：**0**
- 结果：`Ran 837 tests`，`OK (skipped=1)`（含通过 load_tests 注入的 more.py / recipes.py doctest）

## 覆盖率（无阈值，如实报告）

- 行覆盖率：**99.69%**（1950/1956 statements）
- 口径：`coverage run --source more_itertools -m unittest discover -s tests -v`
- 说明：task/plan 未规定覆盖率阈值，仅如实记录实测值，不编造达标结论。
