import pytest

from semver import Version


class IndexValue:
    """An object exposing the :meth:`__index__` protocol."""

    def __init__(self, value):
        self._value = value

    def __index__(self):
        return self._value


class IntOnlyValue:
    """An object exposing only ``__int__``, not ``__index__``."""

    def __init__(self, value):
        self._value = value

    def __int__(self):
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
    "version, index, expected",
    [
        ("1.2.3-rc.0+build.0", 0, 1),
        ("1.2.3-rc.0+build.0", 1, 2),
        ("1.2.3-rc.0+build.0", 2, 3),
        ("1.2.3-rc.0+build.0", 3, "rc.0"),
        ("1.2.3-rc.0+build.0", 4, "build.0"),
    ],
)
def test_version_info_should_be_accessed_with_index_protocol(version, index, expected):
    version_info = Version.parse(version)
    assert version_info[IndexValue(index)] == expected
    assert version_info[IndexValue(index)] == version_info[index]


@pytest.mark.parametrize("index", [-1, -2, -3])
def test_version_info_should_throw_index_error_when_negative_index_protocol(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[IndexValue(index)]


def test_version_info_should_throw_type_error_for_non_indexable():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[object()]


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        ("1.2.3-rc.0+build.0", slice(IndexValue(0), IndexValue(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(IndexValue(0), IndexValue(2)), (1, 2)),
        (
            "1.2.3-rc.0+build.0",
            slice(IndexValue(3), IndexValue(5)),
            ("rc.0", "build.0"),
        ),
        (
            "1.2.3-rc.0+build.0",
            slice(IndexValue(0), IndexValue(5), 2),
            (1, 3, "build.0"),
        ),
        ("1.2.3-rc.0+build.0", slice(None, IndexValue(3)), (1, 2, 3)),
        (
            "1.2.3-rc.0+build.0",
            slice(IndexValue(2), None),
            (3, "rc.0", "build.0"),
        ),
        # A single-element slice still returns the scalar, not a tuple
        ("1.2.3-rc.0+build.0", slice(IndexValue(0), IndexValue(1)), 1),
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
        slice(IndexValue(-1), None),
        slice(None, IndexValue(-1)),
        slice(IndexValue(-2), IndexValue(2)),
    ],
)
def test_version_info_should_throw_index_error_when_negative_slice_index_protocol(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


@pytest.mark.parametrize("index", [IntOnlyValue(1), 1.5, "0", None])
def test_version_info_should_throw_type_error_for_non_indexable_index(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(IntOnlyValue(0), 2),
        slice(0, IntOnlyValue(2)),
        slice(1.5, 2),
        slice(0, 1.5),
        slice("0", 2),
        slice(0, "2"),
    ],
)
def test_version_info_should_throw_type_error_for_non_indexable_slice_boundary(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice_object]


@pytest.mark.parametrize("index", [IndexValue(3), IndexValue(4)])
def test_version_info_should_throw_index_error_when_part_undefined_index_protocol(
    index,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [slice(IndexValue(3), IndexValue(4)), slice(IndexValue(4), IndexValue(5))],
)
def test_version_info_should_throw_index_error_when_slice_part_undefined_index_protocol(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[slice_object]
