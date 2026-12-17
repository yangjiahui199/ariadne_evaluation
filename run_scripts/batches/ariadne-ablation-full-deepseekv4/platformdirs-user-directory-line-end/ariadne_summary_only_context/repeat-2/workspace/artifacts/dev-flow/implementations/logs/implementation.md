# implement 实现日志

时间: 2026-12-06T04:18:33Z
结论: succeeded（首次实现）

## 变更
- `src/platformdirs/unix.py` `_get_user_dirs_folder`：读取 user-dirs.dirs 时区分行终止符，无引号值末尾反斜杠仅在跟随 LF/CRLF/CR 时被丢弃，真正位于文件末尾（无换行）时保留字面反斜杠；不跨行拼接、不吞掉下一项。
- `tests/test_unix.py`：增补 4 条参数化回归用例（CRLF+$HOME、CRLF+绝对、LF+绝对、不吞下一项）。

## 关键逻辑
```python
terminated = line.endswith(("\n", "\r"))
stripped = line.removesuffix("\n").removesuffix("\r")
if terminated and stripped.endswith("\\"):
    stripped = stripped.removesuffix("\\")
```

## 验证
- `tests/test_unix.py`：874 passed
- `tests/test_unix.py tests/test_api.py`：1278 passed, 11 skipped
- 目标用例 33 passed（含既有 unquoted-backslash-newline-ends-file 由失败转为通过）
