# 本地验证日志（UT）

## 构建

命令: `python3 setup.py build_ext --inplace`
退出码: 0
结果: 成功编译 simplejson/_speedups.c 并生成 simplejson/_speedups.cpython-311-x86_64-linux-gnu.so（构建产物 build/ 与 .so 不提交）。

## UT（主命令，按本轮任务要求）

命令: `python3 -m unittest discover -s simplejson/tests`
退出码: 0
结果: Ran 225 tests in 0.520s — OK (skipped=30)
（此时 C 扩展已加载，该命令覆盖 C 后端路径。）

## UT（双路径补充验证，覆盖 ACC-6）

命令: `python3 -m simplejson.tests._cibw_runner .`
退出码: 0
结果: Ran 456 tests in 1.174s — OK (skipped=71)
（_cibw_runner 先跑 C 加速路径，再经 NoExtensionTestSuite 跑纯 Python 路径。）

## C 编码器接线校验（ACC-7）

```
import simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
assert simplejson.encoder.c_make_encoder is make_encoder
assert simplejson.scanner.c_make_scanner is make_scanner
```
校验成立：c_make_encoder is make_encoder = True，c_make_encoder is not None = True。

## 结论

- 主 UT 命令与双路径验证均通过，退出码 0。
- 未执行模拟编译、部署、功能测试、AB 或 CD。
