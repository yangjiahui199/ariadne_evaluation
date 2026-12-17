修复完成。

## 问题原因

`fit()` 中 `_validate_data` 已经把 DataFrame 转成 ndarray 并记录了 `feature_names_in_`；随后当 `contamination != "auto"` 时，`fit()` 调用 `self.score_samples(X)` 计算 `offset_`，而 `score_samples` 会对这个 ndarray 再做一次 `_validate_data(reset=False)`，于是触发了 "X does not have valid feature names" 警告。

## 修改（`sklearn/ensemble/_iforest.py`）

- 新增私有方法 `_score_samples(X)`，假设输入已通过校验，只计算分数；
- `score_samples()` 保留原有的 `check_is_fitted` + `_validate_data` 校验，然后委托给 `_score_samples`；
- `fit()` 计算 `offset_` 时改为直接调用 `_score_samples(X)`，避免对已校验数据二次校验。

这样既消除了 `fit` 的误报警告，又保留了用户对已用 DataFrame 拟合的模型传入 ndarray 调用 `predict`/`score_samples` 时本应出现的警告。

## 验证

- 复现脚本：`IsolationForest(random_state=0, contamination=0.05).fit(DataFrame)` 在 `warnings.simplefilter("error")` 下通过；DataFrame 上 `predict`/`score_samples` 无警告；ndarray 上 `predict` 仍正确给出该警告。
- `.swe-bench/run-tests`：`sklearn/ensemble/tests/test_iforest.py` **21 passed**。
- `sklearn/tests/test_common.py -k IsolationForest`：**46 passed, 1 xfailed, 1 xpassed**（与基线一致的预期 xfail/xpass）。

改动仅限 `sklearn/ensemble/_iforest.py`，未触碰测试文件。