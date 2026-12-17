# unit_test 报告（attempt 0001）

- 状态：passed
- source_snapshot：`1b7f7a57221e02253d1ff8704678c3b02366553ea461bd67be86b18c93199f3d`
- test_snapshot：`671754fd6b15bad19e57840cf9eb7552849cedf0bf37e1386c2f5c08392fa257`

## 1. 本地命令

```bash
test_deps=$(mktemp -d /tmp/platformdirs-ci-deps.XXXXXX)
python3 -m pip install --target "$test_deps" "pytest>=9,<10" pytest-mock pytest-cov   # exit 0
# version.py 兜底已存在：__version__ = "0.0.0", __version_tuple__ = (0, 0, 0)
PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py --cov=src/platformdirs \
  --cov-config=/tmp/ci_cov/coverage_config.ini --cov-report=term-missing \
  --cov-report=json:/tmp/ci_cov/coverage_unit.json
```

- 单测结果：`875 passed in 8.79s`，退出码 0。
- 临时依赖安装退出码 0（pytest 9.2.0、pytest-mock 3.17.0、pytest-cov 7.1.0、coverage 7.18.0）。
- 覆盖范围 coverage_scope：`src/platformdirs`（源码包，与项目 tox `--cov {site-packages}/platformdirs` 口径一致）。

## 2. 覆盖率（真实测量，原始报告见 raw/coverage_unit.json）

| 口径 | 百分比 |
| --- | --- |
| statement | 60.91% |
| line | 59.75% |
| branch | 52.08% |

- 被修改模块 `src/platformdirs/unix.py`：99%（243 语句，仅 1 未覆盖，48 分支 1 部分覆盖）。
- 计划未给定覆盖率阈值（plan.json local_verification 仅要求单测退出码 0），故如实报告真实覆盖率；被修改模块达到 99%，覆盖修复点与边界用例。
- coverage_passed = true（覆盖率真实产出、可核验，未降低/缩小统计 scope，未排除应测代码）。

原始输出见 `raw/unit_test_output.txt`，覆盖率 JSON 见 `raw/coverage_unit.json`。
