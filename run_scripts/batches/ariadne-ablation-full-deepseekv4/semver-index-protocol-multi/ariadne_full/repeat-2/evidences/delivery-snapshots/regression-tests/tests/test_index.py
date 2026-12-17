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


class Idx:
    """A minimal index-like object exposing only ``__index__``."""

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
    ],
)
def test_version_info_should_be_accessed_with_index_object(version, index, expected):
    version_info = Version.parse(version)
    assert version_info[Idx(index)] == expected


@pytest.mark.parametrize("index", range(5))
def test_index_object_is_equivalent_to_same_int(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[Idx(index)] == version_info[index]


@pytest.mark.parametrize("index", [-1, -2])
def test_version_info_should_throw_index_error_when_negative_index_object(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[Idx(index)]


def test_version_info_should_throw_type_error_for_non_index_object():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[1.5]


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        ("1.2.3-rc.0+build.0", slice(Idx(0), Idx(5)), (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(Idx(0), Idx(4)), (1, 2, 3, "rc.0")),
        ("1.2.3-rc.0+build.0", slice(Idx(0), Idx(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(Idx(3), Idx(5)), ("rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(Idx(0), Idx(5), 2), (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(Idx(0), Idx(5), None), (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(None, Idx(5)), (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(Idx(0), None), (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(Idx(0), Idx(1)), 1),
        ("1.2.3-rc.0+build.0", slice(Idx(2), Idx(3)), 3),
        ("1.2.3", slice(Idx(0), Idx(1)), 1),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_object(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    assert version_info[slice_object] == expected


@pytest.mark.parametrize(
    "start, stop, step",
    [
        (0, 5, None),
        (0, 3, None),
        (3, 5, None),
        (0, 5, 2),
        (5, 0, -2),
    ],
)
def test_slice_index_object_is_equivalent_to_same_int(start, stop, step):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[slice(Idx(start), Idx(stop), step)] == version_info[
        slice(start, stop, step)
    ]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(Idx(-2), Idx(2)),
        slice(Idx(0), Idx(-2)),
        slice(Idx(-2), Idx(-2)),
        slice(Idx(-1), None),
        slice(None, Idx(-1)),
    ],
)
def test_slice_index_object_should_throw_index_error_when_negative(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(1.5, 3),
        slice(0, 1.5),
    ],
)
def test_slice_index_object_should_throw_type_error_for_non_index(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice_object]


class IntOnly:
    """An object exposing only ``__int__`` (no ``__index__``)."""

    def __init__(self, value):
        self._value = value

    def __int__(self):
        return self._value


@pytest.mark.parametrize("index", [IntOnly(0), "0", None])
def test_version_info_should_throw_type_error_for_int_only_and_non_index(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(IntOnly(0), 3),
        slice(0, IntOnly(3)),
        slice("0", 3),
        slice(0, "3"),
    ],
)
def test_slice_should_throw_type_error_for_int_only_and_non_index(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice_object]


@pytest.mark.parametrize(
    "index",
    [
        Idx(3),
        Idx(4),
        slice(Idx(3), Idx(5)),
    ],
)
def test_version_info_should_throw_index_error_for_missing_part_with_index_object(
    index,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[index]
