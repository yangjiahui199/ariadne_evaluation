# requirement_plan — 需求分析记录（第 5 轮：转为仅文档变更）

## 结论

- 判定：**修改原计划**（plan_action=updated）。最新 task 将本轮目标从「仅测试代码」重构为「仅说明文档变更」，语义发生实质变化，须在原 plan.json/plan.md 上调整而非复用。
- 门禁：五项全部 passed。

## 与现有需求的关系

- 行为基线 R1-R5 保留，但由「回归测试所验证的对象」reframe 为「文档须准确描述的对象」——实现未变，文档须与之对应。
- R6 由「回归测试可被 unittest discover 发现并运行」改为「文档补充位置与完整性」。
- 新增 R7「变更仅限说明文档、不新增功能」。
- 原实现/测试类 TODO（encoder.py、_speedups.c 改动、test_decimal.py 新增用例、独立接口 review）移出本轮范围。

## 需求调整目标效果

1. 文档落点明确为 CHANGES.txt（Unreleased）+ 对应编码参数说明（simplejson/encoder.py、simplejson/__init__.py 的 docstring + index.rst）。
2. 写清 NaN/sNaN/Infinity/-Infinity 在 allow_nan / ignore_nan 下的具体行为（allow_nan=True→规范 token、sNaN→NaN；ignore_nan=True→null；allow_nan=False 默认→ValueError）。
3. 明确有限 Decimal 精度与尾零格式保持原行为、无变化。
4. 验收纳入本地 review 与 `python3 -m unittest discover -s simplejson/tests` 的执行、退出码与结果保存（固定产物路径 artifacts/dev-flow/ci-tests/unit-test/attempts/NNNN/）。
5. 约束收紧为仅文档变更、不新增功能、不改运行时代码与测试逻辑、不执行编译/部署/功能测试/AB/CD（不生成 AB/CD TODO）。

## 关键事实依据（本轮读取）

- simplejson/encoder.py decimalstr（372-392）：is_nan→'NaN'（sNaN 归一）、is_infinite→'Infinity'/'-Infinity'，复用 floatstr 的 allow_nan/ignore_nan；allow_nan 默认 False。
- simplejson/_speedups.c encoder_encode_decimal（2836 起）与纯 Python 一致。
- CHANGES.txt 已有 Unreleased 条目覆盖非有限 Decimal 行为与有限精度保留。
- simplejson/encoder.py、simplejson/__init__.py、index.rst 的 allow_nan/ignore_nan/use_decimal 参数说明当前仅描述 float，为需补充的「对应编码参数说明」落点。
- 单元测试结果保存约定：artifacts/dev-flow/ci-tests/unit-test/attempts/0003/{meta.json,report.md,unittest.exitcode.txt,unittest.log.txt}，退出码 0、Ran 228 tests OK(skipped=30)。

## 门禁自检

- requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 全部 passed（详见 gate.json details）。
- 未生成 AB/CD TODO；invalidated_nodes = [dev_flow_ablation/implement, dev_flow_ablation/ci_test]。
