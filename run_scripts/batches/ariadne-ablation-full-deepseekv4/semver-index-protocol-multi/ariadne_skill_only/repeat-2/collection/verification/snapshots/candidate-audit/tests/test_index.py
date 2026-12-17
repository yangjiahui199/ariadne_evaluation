import pytest

from semver import Version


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


class _Index:
    """Implement the ``__index__`` protocol without being an ``int`` subclass."""

    def __init__(self, value):
        self._value = value

    def __index__(self):
        return self._value


@pytest.mark.parametrize(
    "version, index, expected",
    [
        ("1.2.3-rc.0+build.0", 0, 1),
        ("1.2.3-rc.0+build.0", 1, 2),
        ("1.2.3-rc.0+build.0", 2, 3),
        ("1.2.3-rc.0+build.0", 3, "rc.0"),
        ("1.2.3-rc.0+build.0", 4, "build.0"),
        ("1.2.3", 0, 1),
        ("1.2.3", 2, 3),
    ],
)
def test_version_info_should_be_accessed_with_index_protocol(version, index, expected):
    version_info = Version.parse(version)
    assert version_info[_Index(index)] == expected


@pytest.mark.parametrize("index", [0, 1, 2, 3, 4])
def test_version_info_index_protocol_matches_int(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[_Index(index)] == version_info[index]


@pytest.mark.parametrize("index", [-1, -2, -3, -4, -5])
def test_version_info_should_reject_negative_index_protocol(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[_Index(index)]


def _index_slice(start, stop, step):
    """Build a slice whose non-``None`` bounds implement ``__index__``."""
    return slice(
        _Index(start) if start is not None else None,
        _Index(stop) if stop is not None else None,
        step,
    )


@pytest.mark.parametrize(
    "version, start, stop, step, expected",
    [
        # start and stop implement __index__
        ("1.2.3-rc.0+build.0", 0, 5, None, (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", 0, 3, None, (1, 2, 3)),
        ("1.2.3-rc.0+build.0", 3, 5, None, ("rc.0", "build.0")),
        # step is preserved
        ("1.2.3-rc.0+build.0", 0, 5, 2, (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", None, 5, 2, (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", 5, 0, -2, ("build.0", 3)),
        # default (None) bounds are preserved
        ("1.2.3", None, None, None, (1, 2, 3)),
        ("1.2.3-rc.0+build.0", None, 3, None, (1, 2, 3)),
        ("1.2.3-rc.0+build.0", 3, None, None, ("rc.0", "build.0")),
        # single element return rule is preserved
        ("1.2.3-rc.0+build.0", 0, 1, None, 1),
        ("1.2.3-rc.0+build.0", 4, 5, None, "build.0"),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_protocol(
    version, start, stop, step, expected
):
    version_info = Version.parse(version)
    assert version_info[_index_slice(start, stop, step)] == expected


@pytest.mark.parametrize(
    "version, start, stop, step",
    [
        ("1.2.3", -1, None, None),
        ("1.2.3", None, -1, None),
        ("1.2.3", -2, 2, None),
        ("1.2.3", 2, -2, None),
        ("1.2.3", -2, -2, None),
    ],
)
def test_version_info_should_reject_negative_slice_index_protocol(
    version, start, stop, step
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[_index_slice(start, stop, step)]


class _IntOnly:
    """Implement ``__int__`` but not ``__index__``."""

    def __init__(self, value):
        self._value = value

    def __int__(self):
        return self._value


@pytest.mark.parametrize(
    "index",
    [
        1.5,
        "1",
        b"1",
        None,
        _IntOnly(1),
    ],
)
def test_version_info_should_reject_non_index_direct_index(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize("bound", [1.5, "1", _IntOnly(1)])
def test_version_info_should_reject_non_index_slice_start(bound):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice(bound, 2)]


@pytest.mark.parametrize("bound", [1.5, "1", _IntOnly(1)])
def test_version_info_should_reject_non_index_slice_stop(bound):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice(0, bound)]
