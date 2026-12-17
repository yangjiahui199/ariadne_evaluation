完成。

本轮 `ci_test`（任务：有表头及非法混合的行为保持）已核验通过并写入固定门禁文件。

**执行结果：**
- 隔离测试依赖安装成功（pytest 9.2.0、xlrd、odfpy、openpyxl）。
- 本地 review：基线 manifest 与当前 review manifest 逐路径 sha256 对比，仅 `src/tablib/core.py`（`stack_cols`）与 `tests/test_tablib.py`（stack_cols 相关用例）变化，无新增/删除文件，均在允许范围内。
- UT：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → 退出码 0，`8 passed, 156 deselected`。
- 行为核验：双有表头沿用原表头拼接、仅一侧有表头抛 `HeadersNeeded`、行数不匹配抛 `InvalidDimensions`、无表头按数字位置拼接且保持无表头。

**落盘：**
- `artifacts/dev-flow/ci-tests/result.json` → `{"conclusion": "succeeded"}`
- 业务证据已保存到 `ci.json`、`gate.json`、`input.json`、`results.jsonl` 及 `rule-review/attempts/0003/`、`unit-test/attempts/0003/`。

按任务要求仅执行 review + UT，未执行模拟编译/部署/功能测试/AB/CD。