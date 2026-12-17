from inspect import Parameter, Signature
from pathlib import Path
from typing import Any, Callable, Dict, List, Union


class Foo:
    pass


class Bar:
    def __init__(self, x, y):
        pass


class Baz:
    def __new__(cls, x, y):
        pass


class Qux:
    __signature__ = Signature(parameters=[Parameter('foo', Parameter.POSITIONAL_OR_KEYWORD),
                                          Parameter('bar', Parameter.POSITIONAL_OR_KEYWORD)])

    def __init__(self, x, y):
        pass


class Quux(List[Union[int, float]]):
    """A subclass of List[Union[int, float]]"""
    pass


Alias = Foo

ScaffoldOpts = Dict[str, Any]
"""ScaffoldOpts docstring"""

FileContents = Union[str, None]
"""FileContents docstring"""

FileOp = Callable[[Path, FileContents, ScaffoldOpts], Union[Path, None]]
"""FileOp docstring"""
