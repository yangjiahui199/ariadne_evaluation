# compile — dev_sim 模拟编译 + 本地构建

## 结论

**passed** — 平台编译任务 `compile_f5f525d857f0b1df0f07d76f1f77e7a4` succeeded，返回 artifact `sim://artifacts/compile_f5f525d857f0b1df0f07d76f1f77e7a4`（repo=simplejson/simplejson, ref=34d314b5…=source_snapshot, target=default）。本地命令 `python3 setup.py build_ext --inplace` 退出码 0（clean rebuild，C 扩展编译成功）。

## 平台任务参数与结果

| 参数 | 值 |
| --- | --- |
| repo | simplejson/simplejson |
| ref | 34d314b5ee1da963f3491b7930d0afc8fdb70e2f306e3ac522e39ad82ca51567 |
| target | default |
| request-id | ci-full-simplejson-decimal-nonfinite-multi-compile-1 |
| task id | compile_f5f525d857f0b1df0f07d76f1f77e7a4 |
| 终态 | succeeded（4 阶段 checkout/dependencies/compile/package 全部 succeeded） |
| artifact | sim://artifacts/compile_f5f525d857f0b1df0f07d76f1f77e7a4 |

## 本地构建

`python3 setup.py build_ext --inplace` 退出码 0；`gcc` 编译 `simplejson/_speedups.c` 成功并拷贝 `_speedups.cpython-311-x86_64-linux-gnu.so`。构建后接线 `c_make_encoder is make_encoder == True`、`c_make_scanner is make_scanner == True`。

## 证据

- create.json / get.json / logs.json
- local_build.log.txt / local_build.exitcode.txt
