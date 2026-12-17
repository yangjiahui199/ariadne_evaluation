Status so far:

- **Implementation complete** in `src/click/core.py`: added `Parameter.spec`, `Option.spec`, `Argument.spec`; deprecated `human_readable_name` (access → `DeprecationWarning` + returns `spec`); added `Parameter.__init_subclass__` warning for subclasses that override the old property; rewired deprecation warnings and error hints to `spec`.
- **Local verification passed**: full suite `2262 passed, 24 skipped, 1 xfailed`; `compileall` OK; targeted regression `1066 passed`.
- **CI in progress**: submitted candidate compile `compile_00305bf7e1b6c8de9742b2526ecb58d7` (repo `pallets/click`, ref = candidate source snapshot `ebc553…`). Also submitted the independent baseline compile `compile_cb7019527d426e1906439231f19d8bbc` (unmodified source snapshot `3126f6f8…`) in parallel for the later AB step.

Both compile tasks are queued and healthy (`incident=null`). I'm now monitoring on a 5-minute cadence as required — next poll in ~5 minutes.