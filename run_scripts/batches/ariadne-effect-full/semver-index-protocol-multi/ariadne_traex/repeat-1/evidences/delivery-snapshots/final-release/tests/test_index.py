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


class Index:
    """An object that implements the ``__index__`` protocol."""

    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


@pytest.mark.parametrize(
    "version, index, expected",
    [
        ("1.2.3-rc.0+build.0", Index(0), 1),
        ("1.2.3-rc.0+build.0", Index(1), 2),
        ("1.2.3-rc.0+build.0", Index(2), 3),
        ("1.2.3-rc.0+build.0", Index(3), "rc.0"),
        ("1.2.3-rc.0+build.0", Index(4), "build.0"),
        ("1.2.3-rc.0", Index(0), 1),
        ("1.2.3-rc.0", Index(3), "rc.0"),
        ("1.2.3", Index(2), 3),
    ],
)
def test_version_info_should_be_accessed_with_index_protocol(version, index, expected):
    version_info = Version.parse(version)
    assert version_info[index] == expected


@pytest.mark.parametrize("n", [0, 1, 2, 3, 4])
def test_index_protocol_returns_same_value_as_integer_subscript(n):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[Index(n)] == version_info[n]


@pytest.mark.parametrize(
    "index",
    [
        Index(-1),
        Index(-2),
    ],
)
def test_version_info_should_throw_index_error_when_negative_index_protocol(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[index]


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(5)), (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(4)), (1, 2, 3, "rc.0")),
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(Index(3), Index(5)), ("rc.0", "build.0")),
        # Step, including a negative step, is preserved.
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(5), 2), (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(Index(5), Index(0), -2), ("build.0", 3)),
        # None boundaries keep their default semantics.
        ("1.2.3-rc.0+build.0", slice(None, Index(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(Index(3), None), ("rc.0", "build.0")),
        # A single element result is returned as a scalar.
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(1)), 1),
        ("1.2.3-rc.0+build.0", slice(Index(2), Index(3)), 3),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_protocol(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    assert version_info[slice_object] == expected


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(Index(-1), Index(2)),
        slice(Index(0), Index(-1)),
        slice(Index(-2), Index(-1)),
    ],
)
def test_version_info_should_throw_index_error_when_negative_slice_index_protocol(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


class IntOnly:
    """An object that implements ``__int__`` but not ``__index__``."""

    def __init__(self, value):
        self.value = value

    def __int__(self):
        return self.value


@pytest.mark.parametrize(
    "index",
    [
        "0",
        3.0,
        b"0",
        None,
        IntOnly(0),
    ],
)
def test_version_info_should_reject_non_index_direct_subscript(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice("0", 3),
        slice(0, "3"),
        slice(3.0, 5),
        slice(0, 5.0),
        slice(IntOnly(0), 3),
        slice(0, IntOnly(3)),
    ],
)
def test_version_info_should_reject_non_index_slice_boundary(slice_object):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(TypeError):
        version_info[slice_object]


@pytest.mark.parametrize(
    "version, index",
    [
        # Out-of-range access.
        ("1.2.3", 5),
        ("1.2.3-rc.0", 5),
        # Undefined (None) prerelease and build parts.
        ("1.2.3", 3),
        ("1.2.3", 4),
        ("1.2.3-rc.0", 4),
    ],
)
def test_version_info_should_reject_undefined_part(version, index):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[index]
