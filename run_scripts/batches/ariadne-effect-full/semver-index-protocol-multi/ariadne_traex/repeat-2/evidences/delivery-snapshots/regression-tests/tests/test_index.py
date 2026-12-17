import pytest

from semver import Version


class _IndexLike:
    """A minimal object implementing the ``__index__`` protocol."""

    def __init__(self, value: int) -> None:
        self.value = value

    def __index__(self) -> int:
        return self.value

    def __repr__(self) -> str:
        return f"_IndexLike({self.value!r})"


class _IntOnly:
    """An object implementing only ``__int__`` (no ``__index__``)."""

    def __init__(self, value: int) -> None:
        self.value = value

    def __int__(self) -> int:
        return self.value

    def __repr__(self) -> str:
        return f"_IntOnly({self.value!r})"


@pytest.mark.parametrize(
    "version, index, expected",
    [
        # Simple positive indices
        ("1.2.3-rc.0+build.0", 0, 1),
        ("1.2.3-rc.0+build.0", 1, 2),
        ("1.2.3-rc.0+build.0", 2, 3),
        ("1.2.3-rc.0+build.0", 3, "rc.0"),
        ("1.2.3-rc.0+build.0", 4, "build.0"),
        ("1.2.3-rc.0", 0, 1),
        ("1.2.3-rc.0", 1, 2),
        ("1.2.3-rc.0", 2, 3),
        ("1.2.3-rc.0", 3, "rc.0"),
        ("1.2.3", 0, 1),
        ("1.2.3", 1, 2),
        ("1.2.3", 2, 3),
        # Special cases
        ("1.0.2", 1, 0),
    ],
)
def test_version_info_should_be_accessed_with_index(version, index, expected):
    version_info = Version.parse(version)
    assert version_info[index] == expected


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        # Slice indices
        ("1.2.3-rc.0+build.0", slice(0, 5), (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(0, 4), (1, 2, 3, "rc.0")),
        ("1.2.3-rc.0+build.0", slice(0, 3), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(0, 2), (1, 2)),
        ("1.2.3-rc.0+build.0", slice(3, 5), ("rc.0", "build.0")),
        ("1.2.3-rc.0", slice(0, 4), (1, 2, 3, "rc.0")),
        ("1.2.3-rc.0", slice(0, 3), (1, 2, 3)),
        ("1.2.3-rc.0", slice(0, 2), (1, 2)),
        ("1.2.3", slice(0, 10), (1, 2, 3)),
        ("1.2.3", slice(0, 3), (1, 2, 3)),
        ("1.2.3", slice(0, 2), (1, 2)),
        # Special cases
        ("1.2.3-rc.0+build.0", slice(3), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(0, 5, 2), (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(None, 5, 2), (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(5, 0, -2), ("build.0", 3)),
        ("1.2.0-rc.0+build.0", slice(3), (1, 2, 0)),
    ],
)
def test_version_info_should_be_accessed_with_slice_object(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    assert version_info[slice_object] == expected


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", 3),
        ("1.2.3", slice(3, 4)),
        ("1.2.3", 4),
        ("1.2.3", slice(4, 5)),
        ("1.2.3", 5),
        ("1.2.3", slice(5, 6)),
        ("1.2.3-rc.0", 5),
        ("1.2.3-rc.0", slice(5, 6)),
        ("1.2.3-rc.0", 6),
        ("1.2.3-rc.0", slice(6, 7)),
    ],
)
def test_version_info_should_throw_index_error(version, index):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[index]


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", -1),
        ("1.2.3", -2),
        ("1.2.3", slice(-2, 2)),
        ("1.2.3", slice(2, -2)),
        ("1.2.3", slice(-2, -2)),
    ],
)
def test_version_info_should_throw_index_error_when_negative_index(version, index):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[index]


@pytest.mark.parametrize(
    "index",
    [_IndexLike(0), _IndexLike(1), _IndexLike(2), _IndexLike(3), _IndexLike(4)],
)
def test_version_info_should_be_accessed_with_index_protocol_object(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[index] == version_info[index.__index__()]


@pytest.mark.parametrize("index", [_IndexLike(-1), _IndexLike(-2)])
def test_version_info_should_throw_index_error_when_negative_index_protocol_object(
    index,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[index]


@pytest.mark.parametrize("index", [_IndexLike(3), _IndexLike(4), _IndexLike(5)])
def test_version_info_should_throw_index_error_when_index_protocol_object_undefined(
    index,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        # __index__ start and stop
        slice(_IndexLike(0), _IndexLike(5)),
        slice(_IndexLike(0), _IndexLike(4)),
        slice(_IndexLike(0), _IndexLike(3)),
        slice(_IndexLike(3), _IndexLike(5)),
        # mixed __index__ and plain int start/stop
        slice(_IndexLike(0), 5),
        slice(0, _IndexLike(5)),
        # default (None) start or stop
        slice(_IndexLike(0), None),
        slice(None, _IndexLike(3)),
        # step semantics (positive and negative step)
        slice(_IndexLike(0), _IndexLike(5), 2),
        slice(_IndexLike(5), _IndexLike(0), -2),
        # single element slice returns a scalar
        slice(_IndexLike(1), _IndexLike(2)),
        slice(_IndexLike(3), _IndexLike(4)),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_protocol_object(
    slice_object,
):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    plain = slice(
        None if slice_object.start is None else slice_object.start.__index__(),
        None if slice_object.stop is None else slice_object.stop.__index__(),
        slice_object.step,
    )
    assert version_info[slice_object] == version_info[plain]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(_IndexLike(-1), _IndexLike(3)),
        slice(_IndexLike(0), _IndexLike(-1)),
        slice(_IndexLike(-2), _IndexLike(-1)),
    ],
)
def test_version_info_should_throw_index_error_when_slice_index_protocol_object_negative(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


@pytest.mark.parametrize("index", [_IntOnly(0), _IntOnly(3)])
def test_version_info_should_throw_type_error_when_int_only_object(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError, match=r"cannot be interpreted as an integer"):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(_IntOnly(0), 3),
        slice(0, _IntOnly(3)),
    ],
)
def test_version_info_should_throw_type_error_when_int_only_slice_bound(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError, match=r"cannot be interpreted as an integer"):
        version_info[slice_object]


@pytest.mark.parametrize("index", ["0", "2", 1.5, None])
def test_version_info_should_throw_type_error_when_non_index_type(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError, match=r"cannot be interpreted as an integer"):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice("0", 3),
        slice(0, "3"),
        slice(1.5, 3),
        slice(0, 1.5),
    ],
)
def test_version_info_should_throw_type_error_when_non_index_slice_bound(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError, match=r"cannot be interpreted as an integer"):
        version_info[slice_object]


@pytest.mark.parametrize("index", [False, True])
def test_version_info_should_treat_bool_as_int(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[index] == version_info[int(index)]
