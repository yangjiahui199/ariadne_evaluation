# 本地单元测试记录（implement 阶段，仅供 review；CI 由 ci_test 负责）

## 1. 编译 C 扩展（本地验证用，构建产物不提交）

```bash
python3 setup.py build_ext --inplace
```

- 退出码：0
- 结果：`building 'simplejson._speedups' extension` 成功，生成 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`。
- 接线检查：`simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder` 为 True（C 编码器启用）。

## 2. 单后端单元测试（C 路径）

```bash
python3 -m unittest discover -s simplejson/tests
```

- 退出码：0
- 结果：`Ran 225 tests in 0.655s` → `OK (skipped=30)`

## 3. 双后端单元测试（C 路径 + NoExtensionTestSuite 纯 Python 路径）

```bash
python3 -m simplejson.tests._cibw_runner .
```

- 退出码：0
- 结果：`Ran 456 tests in 1.213s` → `OK (skipped=71)`

## 备注

- 完整原始输出见同目录 `ut_discover.log` 与 `ut_cibw_runner.log`。
- 验证后已清理本地构建产物：`build/`、`simplejson/_speedups*.so`、`__pycache__`（不提交、不参与快照）。
