完成。

本轮 `implement`（dev_flow/implement）为 REQ-12「复核累计交付」，仅做 review + 隔离 UT，未制造新功能或改动。

**逐项 review 结论（无缺陷）**
- 实现：`src/semver/version.py` 的 `__getitem__` 用 `operator.index()` 归一化单元素索引与 slice 起点/终点（非 None），保留 `step` 与缺省起止；负值抛 `IndexError("Version index cannot be negative")`、越界抛 `IndexError("Version part undefined")`、`IntOnly`/`str`/`float`/`None` 抛 `TypeError`，未退化为 `int()/__int__`（AC-22）。
- 回归：`tests/test_index.py` 覆盖 `__index__` 单元素（正/负/越界/等价 int）、slice 起止 `__index__`（两侧/单侧/缺省/步长/负步长/单元素规则/负起止）与 `IntOnly`/`str`/`float`/`None` 的 TypeError 边界；无 `skip/xfail`、未放松断言、无外部服务（AC-23）。
- 说明一致：`__getitem__` docstring、`docs/usage/access-parts-through-index.rst`、`changelog.d/511.feature.rst` 三者一致（AC-18/19/20/21）。
- 范围：review manifest 对比基线仅 `changelog.d/511.feature.rst` 新增 + `version.py`/`test_index.py`/rst 修改，均在允许范围内。
- 快照：source/test/review 快照与上一轮完全一致（`c917922a…` / `2664cd30…` / `ad006f5a…`）。

**隔离 UT（命令/退出码/结果已保存到 `logs/review-verify.log`）**
```
PYTHONPATH="src:/tmp/tmp.ygaVBKNArY" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
exit_code: 0
169 passed in 0.24s
```

**产物已落盘**：`implementation.json`（action=reused、invalidated_nodes=[]、REQ-12/TODO-4 已核验）、`gate.json`（四门禁全 passed）、`input.json`、`changes.jsonl`、`logs/review-verify.log`，并原子发布固定结果文件 `artifacts/dev-flow/implementations/result.json`：

```json
{"conclusion": "succeeded"}
```