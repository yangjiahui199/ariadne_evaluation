import pytest

from semver import Version


class _Index:
    """An object exposing the standard :meth:`__index__` protocol."""

    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


class _IntOnly:
    """An object exposing only :meth:`__int__` (no :meth:`__index__`)."""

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
    "version, index",
    [
        ("1.2.3-rc.0+build.0", 0),
        ("1.2.3-rc.0+build.0", 1),
        ("1.2.3-rc.0+build.0", 2),
        ("1.2.3-rc.0+build.0", 3),
        ("1.2.3-rc.0+build.0", 4),
        ("1.2.3", 0),
        ("1.2.3", 1),
        ("1.2.3", 2),
    ],
)
def test_version_info_should_accept_index_protocol(version, index):
    version_info = Version.parse(version)
    assert version_info[_Index(index)] == version_info[index]


def test_version_info_should_reject_negative_index_protocol():
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[_Index(-1)]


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
    "version, start, stop, step",
    [
        ("1.2.3-rc.0+build.0", 0, 5, None),
        ("1.2.3-rc.0+build.0", 0, 5, 2),
        ("1.2.3-rc.0+build.0", 1, 3, None),
        ("1.2.3-rc.0+build.0", None, 5, None),
        ("1.2.3-rc.0+build.0", 3, None, None),
        ("1.2.3-rc.0+build.0", None, 5, 2),
        ("1.2.3-rc.0+build.0", 0, None, 2),
        ("1.2.3", 0, 3, None),
        ("1.2.3", 1, 3, None),
    ],
)
def test_version_info_slice_index_protocol_matches_int(version, start, stop, step):
    version_info = Version.parse(version)
    index_slice = slice(
        None if start is None else _Index(start),
        None if stop is None else _Index(stop),
        step,
    )
    assert version_info[index_slice] == version_info[slice(start, stop, step)]


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        ("1.2.3", slice(_Index(0), _Index(1)), 1),
        ("1.2.3", slice(_Index(1), _Index(2)), 2),
        ("1.2.3", slice(_Index(2), _Index(3)), 3),
    ],
)
def test_version_info_slice_index_protocol_returns_single_element(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    result = version_info[slice_object]
    assert result == expected
    assert not isinstance(result, tuple)


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(_Index(-1), 2),
        slice(2, _Index(-1)),
        slice(_Index(-2), _Index(2)),
        slice(_Index(-2), None),
        slice(None, _Index(-2)),
        slice(_Index(-2), _Index(-1)),
    ],
)
def test_version_info_slice_index_protocol_rejects_negative_bound(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


@pytest.mark.parametrize(
    "index",
    [
        _IntOnly(0),
        _IntOnly(1),
        1.0,
        "1",
    ],
)
def test_version_info_should_reject_non_index_type(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError, match=r"cannot be interpreted as an integer"):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(_IntOnly(0), 2),
        slice(0, _IntOnly(2)),
        slice(0.0, 2),
        slice(0, 2.0),
        slice("0", 2),
        slice(0, "2"),
    ],
)
def test_version_info_slice_should_reject_non_index_type(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError, match=r"cannot be interpreted as an integer"):
        version_info[slice_object]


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
