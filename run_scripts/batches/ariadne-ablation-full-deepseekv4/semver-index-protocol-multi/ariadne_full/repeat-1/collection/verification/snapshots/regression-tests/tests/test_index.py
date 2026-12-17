import pytest

from semver import Version


class Index:
    """An index-like object implementing the standard ``__index__`` protocol."""

    def __init__(self, value: int) -> None:
        self._value = value

    def __index__(self) -> int:
        return self._value


class IntOnly:
    """An object implementing only ``__int__`` (not ``__index__``)."""

    def __init__(self, value: int) -> None:
        self._value = value

    def __int__(self) -> int:
        return self._value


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
    "version, index",
    [
        ("1.2.3-rc.0+build.0", 0),
        ("1.2.3-rc.0+build.0", 1),
        ("1.2.3-rc.0+build.0", 2),
        ("1.2.3-rc.0+build.0", 3),
        ("1.2.3-rc.0+build.0", 4),
        ("1.2.3", 0),
        ("1.2.3", 2),
    ],
)
def test_version_info_should_be_accessed_with_index_object(version, index):
    version_info = Version.parse(version)
    assert version_info[Index(index)] == version_info[index]


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", -1),
        ("1.2.3", -2),
    ],
)
def test_version_info_should_throw_index_error_when_negative_index_object(
    version, index
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[Index(index)]


@pytest.mark.parametrize(
    "index",
    [
        "0",
        1.0,
        IntOnly(0),
    ],
)
def test_version_info_should_throw_type_error_for_non_index_object(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "version, index_slice, expected_int_slice",
    [
        # Both start and stop are __index__ objects
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(5)), slice(0, 5)),
        ("1.2.3-rc.0+build.0", slice(Index(1), Index(4)), slice(1, 4)),
        # Only stop is an __index__ object, start defaults to None
        ("1.2.3-rc.0+build.0", slice(None, Index(3)), slice(None, 3)),
        # Only start is an __index__ object, stop defaults to None
        ("1.2.3-rc.0+build.0", slice(Index(3), None), slice(3, None)),
        # Step is preserved (including negative step)
        ("1.2.3-rc.0+build.0", slice(Index(5), Index(0), -2), slice(5, 0, -2)),
        # Single-element slice keeps returning a scalar
        ("1.2.3-rc.0+build.0", slice(Index(1), Index(2)), slice(1, 2)),
        ("1.2.3", slice(Index(0), Index(2)), slice(0, 2)),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_object(
    version, index_slice, expected_int_slice
):
    version_info = Version.parse(version)
    assert version_info[index_slice] == version_info[expected_int_slice]


def test_version_info_slice_index_object_returns_scalar_for_single_element():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[slice(Index(1), Index(2))] == 2


@pytest.mark.parametrize(
    "version, index_slice",
    [
        ("1.2.3", slice(Index(-2), 2)),
        ("1.2.3", slice(0, Index(-2))),
    ],
)
def test_version_info_should_throw_index_error_when_negative_slice_index_object(
    version, index_slice
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[index_slice]


@pytest.mark.parametrize(
    "index_slice",
    [
        slice(IntOnly(0), 2),
        slice(0, IntOnly(2)),
        slice("0", 2),
        slice(0, "2"),
        slice(1.0, 2),
        slice(0, 2.0),
    ],
)
def test_version_info_should_throw_type_error_for_slice_non_index_object(
    index_slice,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index_slice]


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", Index(3)),
        ("1.2.3", Index(4)),
        ("1.2.3-rc.0", Index(4)),
    ],
)
def test_version_info_should_throw_index_error_when_part_undefined_with_index_object(
    version, index
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[index]
