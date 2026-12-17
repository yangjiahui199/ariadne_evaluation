完成。

dev_flow/implement 阶段已完成并核验通过，固定结果文件已写入 `{"conclusion": "succeeded"}`。

**实现内容：**
- 修复 `boltons/fileutils.py` 中 `rotate_file` 的备份保留逻辑：移除顺延后对 `kept_names[-1]` 的额外 `os.remove`，使 `keep=N` 保留 `.1`–`.N` 共 N 代，`keep=1` 保留 1 代；窗口之外的文件不再被额外清理。
- `tests/test_fileutils.py`：修正满额轮转断言（`.N` 应被保留且内容正确），并新增 `keep=1` 连续轮转、无扩展名、稀疏空洞、窗口外文件保留、`keep=0` ValueError 回归用例。
- `CHANGELOG.md` 新增修复条目。

**本地验证：**
- 单测 `tests/test_fileutils.py`：17 passed
- 编译检查 `compileall boltons`：exit 0
- 功能回归 `tests/test_fileutils.py tests/test_pathutils.py`：22 passed

**门禁四项全通过**（`todos_implemented` / `diff_valid` / `scope_valid` / `snapshot_recorded`），产物与源码快照已落盘：
- `source_snapshot`: `76089b99131ede192c358fa61fad69c39f70790fba5b930cf5a4ba5d9cafc5cc`
- `test_snapshot`: `d5974de5f2bf5f0e2b3c5c469d1c91dab0891bdf7b6226aa67643912caddaf6f`
- `review_snapshot`: `edcc83a24100d50524b4af505079eee83dd4da80fb2f69e12fb04faed7e8e3a7`（仅 3 个预期文件变化，无新增/删除）

CI/AB/CD 属后续节点，未在本阶段标记完成。