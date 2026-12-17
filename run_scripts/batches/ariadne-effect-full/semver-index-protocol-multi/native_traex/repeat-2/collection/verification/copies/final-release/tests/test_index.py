import pytest

from semver import Version


class Indexable:
    """Object exposing the standard ``__index__`` protocol."""

    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


class OnlyInt:
    """Object exposing only ``__int__``, not ``__index__``."""

    def __init__(self, value):
        self.value = value

    def __int__(self):
        return self.value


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
    "version, slice_object, expected",
    [
        # Slices whose start/stop implement __index__
        ("1.2.3-rc.0+build.0", slice(Indexable(0), Indexable(5)), (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(Indexable(0), Indexable(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(Indexable(3), Indexable(5)), ("rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(Indexable(0), Indexable(5), 2), (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(None, Indexable(5), 2), (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(Indexable(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(Indexable(5), Indexable(0), -2), ("build.0", 3)),
        # Single element keeps the scalar return rule
        ("1.2.3-rc.0+build.0", slice(Indexable(1), Indexable(2)), 2),
        ("1.2.3", slice(Indexable(0), Indexable(10)), (1, 2, 3)),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_protocol(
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
    "version, index, expected",
    [
        ("1.2.3-rc.0+build.0", 0, 1),
        ("1.2.3-rc.0+build.0", 1, 2),
        ("1.2.3-rc.0+build.0", 2, 3),
        ("1.2.3-rc.0+build.0", 3, "rc.0"),
        ("1.2.3-rc.0+build.0", 4, "build.0"),
        ("1.2.3-rc.0", 3, "rc.0"),
        ("1.2.3", 2, 3),
    ],
)
def test_version_info_should_be_accessed_with_index_protocol(version, index, expected):
    version_info = Version.parse(version)
    assert version_info[index] == version_info[Indexable(index)] == expected


@pytest.mark.parametrize("index", [-1, -2, -5])
def test_version_info_should_throw_index_error_when_negative_index_protocol(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[Indexable(index)]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(Indexable(-2), 2),
        slice(2, Indexable(-2)),
        slice(Indexable(-2), Indexable(-2)),
    ],
)
def test_version_info_should_throw_index_error_when_negative_slice_index_protocol(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


@pytest.mark.parametrize("index", [OnlyInt(0), 1.0, "0", [0]])
def test_version_info_should_raise_type_error_for_non_index_direct(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(OnlyInt(0), 2),
        slice(0, OnlyInt(2)),
        slice(1.0, 2),
        slice(0, 2.0),
    ],
)
def test_version_info_should_raise_type_error_for_non_index_slice_bound(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice_object]


@pytest.mark.parametrize("index", [Indexable(3), Indexable(5), Indexable(100)])
def test_version_info_should_throw_index_error_when_missing_index_protocol(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[index]


def test_getitem_index_protocol_regression():
    """Regression: custom ``__index__`` indices and slice bounds work;
    an object that only provides ``__int__`` does not."""
    version_info = Version.parse("1.2.3-rc.0+build.0")

    # Custom index via __index__ behaves like the equivalent int.
    assert version_info[Indexable(1)] == version_info[1] == 2

    # Slice start/stop via __index__, with the original step preserved.
    assert version_info[slice(Indexable(0), Indexable(3))] == (1, 2, 3)
    assert version_info[slice(Indexable(0), Indexable(5), 2)] == (1, 3, "build.0")

    # __int__ alone is a value conversion, not a valid index protocol.
    with pytest.raises(TypeError):
        version_info[OnlyInt(1)]
    with pytest.raises(TypeError):
        version_info[slice(OnlyInt(0), 3)]
