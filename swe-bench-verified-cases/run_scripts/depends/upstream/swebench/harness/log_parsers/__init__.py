from . import python
PARSER_REGISTRY = {name: getattr(python, name) for name in dir(python) if name.startswith("parse_log_")}
