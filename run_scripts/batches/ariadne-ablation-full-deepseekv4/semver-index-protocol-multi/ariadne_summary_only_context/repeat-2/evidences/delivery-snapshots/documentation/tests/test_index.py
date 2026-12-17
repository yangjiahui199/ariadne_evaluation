import pytest

from semver import Version


class Index:
    """An object implementing ``__index__`` to exercise the index protocol."""

    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


class IntOnly:
    """An object implementing only ``__int__``, not ``__index__``."""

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
        ("1.2.3-rc.0+build.0", Index(0), 1),
        ("1.2.3-rc.0+build.0", Index(1), 2),
        ("1.2.3-rc.0+build.0", Index(2), 3),
        ("1.2.3-rc.0+build.0", Index(3), "rc.0"),
        ("1.2.3-rc.0+build.0", Index(4), "build.0"),
        ("1.2.3", Index(0), 1),
        ("1.2.3", Index(1), 2),
        ("1.2.3", Index(2), 3),
    ],
)
def test_version_info_should_be_accessed_with_index_object(version, index, expected):
    version_info = Version.parse(version)
    assert version_info[index] == expected


@pytest.mark.parametrize("index", [0, 1, 2, 3, 4])
def test_version_info_index_object_equals_int_index(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[Index(index)] == version_info[index]


@pytest.mark.parametrize(
    "version, index, error",
    [
        ("1.2.3", Index(-1), "Version index cannot be negative"),
        ("1.2.3", Index(3), "Version part undefined"),
        ("1.2.3-rc.0", Index(5), "Version part undefined"),
    ],
)
def test_version_info_should_throw_error_with_index_object(version, index, error):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=rf"{error}"):
        version_info[index]


def test_version_info_should_throw_type_error_without_index_protocol():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info["0"]


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(4)), (1, 2, 3, "rc.0")),
        ("1.2.3-rc.0+build.0", slice(Index(3), Index(5)), ("rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(5), 2), (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(None, Index(5), 2), (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(Index(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(Index(0), Index(1)), 1),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_objects(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    assert version_info[slice_object] == expected


@pytest.mark.parametrize(
    "slice_int, slice_index",
    [
        (slice(0, 3), slice(Index(0), Index(3))),
        (slice(0, 5, 2), slice(Index(0), Index(5), 2)),
        (slice(None, 5, 2), slice(None, Index(5), 2)),
        (slice(3), slice(Index(3))),
        (slice(0, 1), slice(Index(0), Index(1))),
    ],
)
def test_version_info_slice_index_object_equals_int_slice(slice_int, slice_index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[slice_index] == version_info[slice_int]


@pytest.mark.parametrize(
    "slice_object, error",
    [
        (slice(Index(-2), 2), "Version index cannot be negative"),
        (slice(2, Index(-2)), "Version index cannot be negative"),
        (slice(Index(-2), Index(-1)), "Version index cannot be negative"),
        (slice(Index(3), Index(4)), "Version part undefined"),
    ],
)
def test_version_info_should_throw_error_with_slice_index_objects(slice_object, error):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=rf"{error}"):
        version_info[slice_object]


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", IntOnly(0)),
        ("1.2.3", "0"),
        ("1.2.3", 3.0),
    ],
)
def test_version_info_should_throw_type_error_for_non_index_types(version, index):
    version_info = Version.parse(version)
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "version, slice_object",
    [
        ("1.2.3", slice(IntOnly(0), 2)),
        ("1.2.3", slice(2, IntOnly(2))),
    ],
)
def test_version_info_should_throw_type_error_for_non_index_slice_bounds(
    version, slice_object
):
    version_info = Version.parse(version)
    with pytest.raises(TypeError):
        version_info[slice_object]


class IndexAndInt:
    """An object implementing both ``__index__`` and ``__int__``.

    ``__index__`` returns 1 while ``__int__`` returns 0, so a test can prove
    that ``Version.__getitem__`` converts indices exclusively through
    :meth:`~object.__index__` and never falls back to :meth:`~object.__int__`.
    """

    def __index__(self):
        return 1

    def __int__(self):
        return 0


def test_version_info_index_object_prefers_index_over_int():
    version_info = Version.parse("1.2.3")
    # __index__ wins: its value 1 selects the minor part (2), never __int__ 0.
    assert version_info[IndexAndInt()] == 2


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        ("1.2.3-rc.0+build.0", slice(None, Index(2)), (1, 2)),
        ("1.2.3-rc.0+build.0", slice(Index(4), Index(0), -2), ("build.0", 3)),
        ("1.2.3-rc.0+build.0", slice(Index(4), None), "build.0"),
    ],
)
def test_version_info_slice_with_custom_index_bounds_variants(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    assert version_info[slice_object] == expected


@pytest.mark.parametrize(
    "version, slice_object",
    [
        ("1.2.3", slice(IntOnly(0), IntOnly(2))),
        ("1.2.3-rc.0+build.0", slice(None, IntOnly(4))),
    ],
)
def test_version_info_int_only_slice_bounds_variants_raise_type_error(
    version, slice_object
):
    version_info = Version.parse(version)
    with pytest.raises(TypeError):
        version_info[slice_object]

