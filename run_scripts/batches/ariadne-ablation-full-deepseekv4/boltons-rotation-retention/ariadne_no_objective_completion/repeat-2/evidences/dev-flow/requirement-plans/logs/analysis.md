# 需求分析记录

## 1. 前置核验

- 读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。
- 结论：主线前置完整成功，本阶段无需 prepare_required。

## 2. 现状核验

- 无已有 `artifacts/dev-flow/requirement-plans/` 主计划产物（目录在分析前不存在 plan.json/gate.json/result.json）。
- 判定：首次创建（plan_action=created）。

## 3. 缺陷定位与只读复现

- 读取 `boltons/fileutils.py` `rotate_file`（约 L697-730）。
- 逻辑：构造 `kept_names`（root.1.ext .. root.keep.ext），`fns = [filename] + kept_names`，逆序把每个存在的 orig_name rename 到 next；顺延结束后执行 `if os.path.exists(kept_names[-1]): os.remove(kept_names[-1])`。
- 根因：`kept_names[-1]` 是保留窗口内最老一代（顺延后的最新写入位置），并非窗口外文件；该额外 os.remove 删除了刚刚顺延进来的最老备份。
- 只读复现（/tmp 临时目录，未改动仓库代码）：
  - keep=5 满窗口（app.log + app.1.log..app.5.log）：轮转后仅剩 4 个备份（N-1）。
  - keep=1 连续两次轮转：无备份。
  - 去掉该 os.remove 后：keep=5 满窗口保留 5 个备份且内容顺延正确；keep=1 保留 `.1` 且内容为最新；稀疏（app.log + app.3.log）保留空洞（.1、.4）。
  - keep=0：抛 ValueError 且原文件不变。

## 4. 需求与验收映射

- 需求 R1-R10、验收 A1-A11、TODO T1-T10，映射关系见 plan.json。
- 用户明确要求 AB（R8）与 CD（R9），故生成对应 T9/T10 TODO（符合 main.md 中 AB/CD TODO 仅在用户要求时生成）。

## 5. 门禁自检

- 五项检查全部 passed（见 gate.json）。
- 未修改任何生产/测试代码，未执行 CI/AB/CD（符合本阶段边界）。
