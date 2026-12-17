import pytest

from semver import Version


class _Index:
    """Minimal object implementing the index protocol (``__index__``)."""

    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


class _IntOnly:
    """Object implementing only ``__int__``, not the index protocol."""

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


def test_version_info_should_accept_index_protocol_object():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    for i in range(5):
        assert version_info[_Index(i)] == version_info[i]


def test_version_info_index_protocol_object_keeps_negative_restriction():
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[_Index(-1)]


def test_version_info_should_raise_type_error_for_non_index_object():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info["1"]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(0, 3),
        slice(0, 5),
        slice(1, 4),
        slice(1, 2),
        slice(3, 5),
        slice(0, 5, 2),
        slice(1, 5, 2),
        slice(3),
        slice(None, 4),
        slice(1, None),
        slice(None, None, 2),
    ],
)
def test_version_info_should_accept_index_protocol_object_in_slice(slice_object):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    start = None if slice_object.start is None else _Index(slice_object.start)
    stop = None if slice_object.stop is None else _Index(slice_object.stop)
    index = slice(start, stop, slice_object.step)
    assert version_info[index] == version_info[slice_object]


def test_version_info_index_protocol_slice_single_element_returns_scalar():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    result = version_info[slice(_Index(1), _Index(2))]
    assert result == 2
    assert not isinstance(result, tuple)


@pytest.mark.parametrize(
    "index",
    [
        slice(_Index(-2), 2),
        slice(2, _Index(-2)),
        slice(_Index(-2), _Index(-2)),
        slice(None, _Index(-1)),
    ],
)
def test_version_info_index_protocol_slice_keeps_negative_restriction(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[index]


@pytest.mark.parametrize(
    "index",
    [
        _IntOnly(1),
        slice(_IntOnly(1), 3),
        slice(1, _IntOnly(3)),
    ],
)
def test_version_info_should_reject_int_only_object(index):
    # An object that only implements __int__ (not __index__) must not be
    # accepted as an index or as a slice start/end.
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize("index", ["1", 1.5, b"1", None])
def test_version_info_should_reject_non_index_types_as_index(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "index",
    [
        slice("1", 3),
        slice(1, "3"),
        slice(1.5, 3),
        slice(1, 3.5),
    ],
)
def test_version_info_should_reject_non_index_types_in_slice(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "version, index",
    [
        # Missing prerelease part
        ("1.2.3", 3),
        # Missing build part
        ("1.2.3", 4),
        ("1.2.3-rc.0", 4),
        # Out of range
        ("1.2.3", 5),
        ("1.2.3-rc.0", 6),
    ],
)
def test_version_info_should_reject_missing_or_out_of_range_part(version, index):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[_Index(index)]
