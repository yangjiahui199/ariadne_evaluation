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


class _Indexable:
    """Helper implementing the ``__index__`` protocol for subscript access."""

    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


class _BadIndexable:
    """Helper whose ``__index__`` returns a non-int, violating the protocol."""

    def __index__(self):
        return "1"


class _IntOnly:
    """Helper implementing only ``__int__``, not the ``__index__`` protocol."""

    def __init__(self, value):
        self.value = value

    def __int__(self):
        return self.value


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
def test_version_info_should_be_accessed_with_index_object(version, index, expected):
    version_info = Version.parse(version)
    indexable = _Indexable(index)
    assert version_info[indexable] == expected
    assert version_info[indexable] == version_info[indexable.__index__()]


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", 3),
        ("1.2.3", 5),
        ("1.2.3-rc.0", 6),
    ],
)
def test_version_info_should_throw_index_error_for_out_of_range_index_object(
    version, index
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[_Indexable(index)]


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", -1),
        ("1.2.3", -2),
    ],
)
def test_version_info_should_throw_index_error_for_negative_index_object(
    version, index
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[_Indexable(index)]


def test_version_info_should_throw_type_error_for_non_int_index_object():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[_BadIndexable()]


def test_version_info_should_throw_type_error_for_object_without_index():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info["0"]


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        # start and stop both implement __index__
        ("1.2.3-rc.0+build.0", slice(_Indexable(0), _Indexable(5)),
         (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(_Indexable(0), _Indexable(3)), (1, 2, 3)),
        ("1.2.3", slice(_Indexable(0), _Indexable(2)), (1, 2)),
        # step is preserved (positive and negative)
        ("1.2.3-rc.0+build.0", slice(_Indexable(0), _Indexable(5), 2),
         (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(_Indexable(5), _Indexable(0), -2),
         ("build.0", 3)),
        # one side defaults to None while the other implements __index__
        ("1.2.3-rc.0+build.0", slice(None, _Indexable(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(_Indexable(3), None), ("rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(None, _Indexable(5)), (1, 2, 3, "rc.0", "build.0")),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_objects(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    assert version_info[slice_object] == expected

    start = slice_object.start
    stop = slice_object.stop
    step = slice_object.step
    int_start = start.__index__() if start is not None else None
    int_stop = stop.__index__() if stop is not None else None
    assert version_info[slice_object] == version_info[slice(int_start, int_stop, step)]


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        ("1.2.3", slice(_Indexable(0), _Indexable(1)), 1),
        ("1.2.3-rc.0+build.0", slice(_Indexable(3), _Indexable(4)), "rc.0"),
        ("1.2.3-rc.0+build.0", slice(_Indexable(4), _Indexable(5)), "build.0"),
    ],
)
def test_version_info_slice_index_objects_returns_single_element(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    assert version_info[slice_object] == expected


@pytest.mark.parametrize(
    "version, slice_object",
    [
        ("1.2.3", slice(_Indexable(0), _Indexable(0))),
        ("1.2.3", slice(_Indexable(3), _Indexable(3))),
    ],
)
def test_version_info_should_throw_index_error_for_empty_slice_index_objects(
    version, slice_object
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[slice_object]


@pytest.mark.parametrize(
    "version, slice_object",
    [
        ("1.2.3", slice(_Indexable(-1), _Indexable(2))),
        ("1.2.3", slice(_Indexable(0), _Indexable(-1))),
        ("1.2.3", slice(_Indexable(-2), _Indexable(-1))),
    ],
)
def test_version_info_should_throw_index_error_for_negative_slice_index_objects(
    version, slice_object
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(_BadIndexable(), 2),
        slice(0, _BadIndexable()),
    ],
)
def test_version_info_should_throw_type_error_for_non_int_slice_index_objects(
    slice_object
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice_object]


def test_version_info_should_throw_type_error_for_int_only_index_object():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[_IntOnly(0)]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(_IntOnly(0), 2),
        slice(0, _IntOnly(2)),
    ],
)
def test_version_info_should_throw_type_error_for_int_only_slice_index_objects(
    slice_object
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice_object]
