Both compile tasks are queued (candidate `compile_dfb060c119bacb17ad9ae842161b74e6`, baseline `compile_4c5c53bf285594638a101dca39915bc7`) and healthy. The 5-minute poll is running in the background; I'll check status again when it completes.

The code change is minimal and correct — only the six rich-comparison entry points now guard `isinstance(other, Message)` and return `NotImplemented` otherwise, leaving `__cmp__` and Message-to-Message semantics untouched.

I'll continue tracking the pipeline once the poll interval elapses.