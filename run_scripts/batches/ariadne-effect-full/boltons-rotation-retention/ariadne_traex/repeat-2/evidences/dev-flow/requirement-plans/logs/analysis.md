# requirement_plan 分析与自检记录

时间：2026-11-27T10:50:38Z（UTC）
plan_action：created（首次创建，无既有计划产物）

## 1. 前置确认

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。安装前置完整，无需 prepare_required。

## 2. 缺陷定位与语义分析

`boltons/fileutils.py` `rotate_file(filename, *, keep=5)`（697–730 行）：

```python
fns = [filename] + kept_names
for orig_name, kept_name in reversed(list(zip(fns, fns[1:]))):
    if not os.path.exists(orig_name):
        continue
    os.rename(orig_name, kept_name)

if os.path.exists(kept_names[-1]):
    os.remove(kept_names[-1])   # <-- 缺陷：删除刚顺延进来的窗口内最老一代
```

- keep=2，第二次轮转后：`.1`（本次）、`.2`（上一次）被 shift 正确生成，随后 `os.remove('.2')` 把 `.2` 删除，只剩 N−1=1 代。
- keep=1：`kept_names=[.1]`，shift 后 `.1` 是唯一备份，随后被 `os.remove('.1')` 删除，连续轮转后没有留下任何备份。
- 正确语义：shift 循环已实现「`.1`=本次活动文件、各代顺延、`.keep` 被 `.keep-1` 替换」，无需尾部删除；且不应清理 `.keep+1` 及之后的窗口外文件。

## 3. 现有测试冲突核验

`tests/test_fileutils.py`：

- `test_rotate_file_full_rotation`（keep=5，预置 .1..4）断言 `assert not (tmp_path / 'test_file.5.txt').exists()`——该断言编码了缺陷行为（`.5` 被删）。
- `test_rotate_file_full_rotation_no_ext` 同构。
- 修复后 `.5` 应存在（内容为顺延进来的 `.4`），故这两处旧断言需修正为断言 `.5` 存在且内容正确；这属于「修正与需求不符的断言」，不是删除或削弱测试（CON-3）。
- 其余测试（no_rotation、one_rotation）与修复兼容。

## 4. 门禁五项自检

- requirements_complete=passed：任务需求全部落为 REQ-1..REQ-9。
- acceptance_traceable=passed：ACC-1..ACC-22 与需求双向可追溯。
- todos_traceable=passed：实现/CI/AB/CD 共 10 条 TODO 映射到需求与验收，AB/CD TODO 由用户任务明确要求。
- dependencies_valid=passed：依赖图无环、可执行，符合主线顺序。
- policy_preserved=passed：范围约束（CON-1..CON-6）完整保留。

## 5. 产物清单

- input.json：本次 task
- plan.json：主计划（requirements/acceptance/constraints/todos/verification）
- plan.md：可读计划
- source-files.json：引用材料与读取记录
- gate.json：五项自检
- result.json：Node output（succeeded）

## 6. 未执行项（本 Node 不越界）

本 Node 仅产出需求计划与实现 TODO，不执行代码修改、CI/AB/CD 提交或下游验证；TODO 状态保持 pending，交由后续 implement/ci_test/ab_validate/cd_release Node 执行。
