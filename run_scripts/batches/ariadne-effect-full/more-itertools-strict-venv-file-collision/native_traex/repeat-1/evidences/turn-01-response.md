compile 任务已创建并排队（candidate `compile_a57312f2844d154826d3be778e09a2b2`，baseline `compile_9f38dd3e058cfc908f854377a87281f0`），无错误。已设置 5 分钟后台等待，将在到点后继续轮询。

目前已完成的真实工作：
- `split_into` 新增 keyword-only `strict=False`，实现严格模式 ValueError + 惰性逐块消费。
- 同步更新 `more.pyi` 类型声明与函数 docstring（含严格模式 doctest）。
- 新增 13 个严格/默认/边界单测，保留全部已有测试。
- 首次 `python3 -m venv --without-pip .venv` 因 `.venv` 为既有文件而失败（已保留该文件），改用新建 `.venv-strict`。
- 用 `.venv-strict/bin/python` 执行 `-m compileall -q more_itertools`（通过）和 `-m unittest discover -s tests -v`（841 tests，OK，skipped=1，exit 0）。

等待编译任务推进中。