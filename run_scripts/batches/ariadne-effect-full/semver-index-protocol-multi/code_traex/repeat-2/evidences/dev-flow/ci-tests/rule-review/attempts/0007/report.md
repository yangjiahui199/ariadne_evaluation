# Rule Review — attempt 0007（task#8 复核累计交付）

- plan_id: `semver-index-protocol`
- checked_at: 2026-11-28T13:01:43Z
- review_snapshot: `a5a31e3be527b375a10bf400489e8298b64e0b29282aed9393f9c3321a38de88`（191 项）
- baseline_snapshot: `1247990f0acac77747f939ec0074594b73441a3f9d43c5b3eac50c8cfa16eac1`（191 项）

## 1. 目录与受保护路径

- review manifest 相对基线：`added=[]`、`removed=[]`、`changed=["src/semver/version.py", "tests/test_index.py"]`。
- 仅这两个文件变化，均落在允许范围 C-1（`src/semver/version.py`、`tests/test_index.py`）内；未触碰受保护路径（`pyproject.toml`、`uv.lock`、`tox.ini`、`.pytest.ini`、`src/semver/_deprecated.py`、`src/semver/cli.py` 及 `tests/` 下其他测试文件）。
- task#8 为复核 + UT 轮，本轮未制造任何新改动；source/test/review 三组快照与 task#7 完全一致（source=`ce7504b0…`、test=`9aacdb08…`、review=`a5a31e3b…`）。

## 2. 逐项一致性 review（对应 AC-18）

| 项 | 结论 |
| --- | --- |
| 非 slice 下标用 `operator.index`（int 与 `__index__` 对象等价） | 通过：`__getitem__` 对非 slice 索引调用 `operator.index(index)` 后构造 `slice(index, index+1)` |
| slice start/stop 支持 `__index__`，None 缺省与 step 保持 | 通过：start/stop 非 None 时用 `operator.index` 转 int，以 `slice(start, stop, index.step)` 重建，None 与 step 原样保留 |
| 负直接索引（int 与 `__index__` 对象）与负切片边界仍抛 `IndexError('Version index cannot be negative')` | 通过：负索引检查在 `operator.index` 之后、`index.start/stop < 0` 抛该 IndexError |
| 缺失版本部分抛 `IndexError('Version part undefined')` | 通过：过滤 None 后结果为空抛该 IndexError |
| 仅 `__int__` 对象与 float/str 等非索引类型抛 TypeError | 通过：`operator.index` 不认 `__int__`/float/str，天然抛 `TypeError('... object cannot be interpreted as an integer')` |
| `tests/test_index.py` 回归覆盖上述边界 | 通过：新增 `_Index`（`__index__`）、`_IntOnly`（仅 `__int__`）、直接下标/slice 正负/缺省/单元素/非法类型用例齐全 |
| `__getitem__` docstring 三类说明与兼容例子与实际行为一致 | 通过：注入 `semver/Version` 命名空间运行 `Version.__getitem__.__doc__` 11 例，0 失败 |

## 3. 结论

无违规、无缺陷；本轮未制造新功能或改动。status=passed。
