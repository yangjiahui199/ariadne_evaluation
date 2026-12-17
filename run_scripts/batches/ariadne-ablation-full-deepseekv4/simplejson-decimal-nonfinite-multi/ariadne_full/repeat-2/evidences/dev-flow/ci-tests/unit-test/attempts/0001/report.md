# unit_test 执行结果（attempt 0001）

结论：**通过**（exit_code=0）。

## 命令

```bash
python3 -m unittest discover -s simplejson/tests
```

## 结果

```
Ran 226 tests in 0.608s

OK (skipped=30)
```

- 退出码：0（全部通过）。
- 30 个 skip 为套件中与运行环境/可选依赖相关的既有跳过（非本修复引入的失败）。
- 额外定向运行 `python3 -m unittest simplejson.tests.test_decimal -v`：12 个用例全部 OK，其中 6 个为本次新增的非有限 Decimal 用例。

## 前后端一致性（AC-6）

- C 后端：编译 `.so` 后运行（本 attempt 即 C 路径）。
- 纯 Python 后端：`simplejson._toggle_speedups(False)` 后手动核验，`NaN`/`sNaN`→`NaN`、`Infinity`→`Infinity`、`-Infinity`→`-Infinity`（allow），全部→`null`（ignore），默认→`ValueError`（deny），键位置一致；有限精度保留。

## 接线核验

```python
import simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
assert simplejson.encoder.c_make_encoder is make_encoder   # True
assert simplejson.scanner.c_make_scanner is make_scanner   # True
```

C 编码器保持启用，未以禁用 C 扩展作为手段（CON-3 满足）。
