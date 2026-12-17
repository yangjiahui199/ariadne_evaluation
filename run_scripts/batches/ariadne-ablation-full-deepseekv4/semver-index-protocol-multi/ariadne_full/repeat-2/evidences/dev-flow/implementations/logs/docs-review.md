# 索引文档复核：docs/usage/access-parts-through-index.rst

- 复核对象：`docs/usage/access-parts-through-index.rst`
- 结论：**无需改动**
- 理由：
  - 该文档以整数下标（`ver[0]`..`ver[4]`）、切片（`ver[0:3]`、`slice(0,3)`）描述 `Version.__getitem__` 的下标语义，并说明负数或未定义部分抛 `IndexError`。
  - 本次实现（REQ-1/REQ-2 直接下标，REQ-8/REQ-9/REQ-10 切片 start/stop）仅新增对实现了 `__index__` 的对象的下标支持：此类对象先经 `operator.index` 规范化为其 `__index__()` 返回的整数，随后行为与同整数下标/切片完全一致。
  - 切片 `start`/`stop` 为 `None` 时保持缺省/省略语义，`step` 原样透传，与文档所述 `slice` 语义一致；单元素返回单元素、负数抛 `IndexError: Version index cannot be negative` 等既有规则均不变。
  - 边界语义（REQ-13/REQ-14）：仅实现 `__int__`（不实现 `__index__`）的对象与其他非索引类型（float、str 等）在直接下标与切片 start/stop 位置仍抛 `TypeError`；缺失/未定义版本部分（越界或 prerelease/build 为 None）仍抛 `IndexError: Version part undefined`。这些均属文档已描述的整数/切片与未定义部分语义的固化，`operator.index` 规范化不改变缺失部分判定，无需新增说明。
  - 因此 `__index__` 对象在语义上等价于文档中已描述的整数下标/切片，文档无需新增说明，也无需修改既有示例。
- 变更落实：`changelog.d/503.bugfix.rst` 已新增并补充 bugfix newsfragment 描述该行为变更（直接下标与切片 start/stop 支持 `__index__`），用户可见变更由 changelog 记录。
