import pytest

from semver import Version


class IndexLike:
    """A subscript object that only implements the ``__index__`` protocol."""

    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


class IndexAndIntLike:
    """Implements ``__index__`` and ``__int__`` with different results."""

    def __index__(self):
        return 1

    def __int__(self):
        return 0


class IntOnly:
    """Implements ``__int__`` but not ``__index__``."""

    def __int__(self):
        return 1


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
    "index, expected",
    [
        (0, 1),
        (1, 2),
        (2, 3),
        (3, "rc.0"),
        (4, "build.0"),
    ],
)
def test_version_info_should_be_accessed_with_index_protocol(index, expected):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[IndexLike(index)] == expected
    assert version_info[IndexLike(index)] == version_info[index]


def test_version_info_index_protocol_takes_precedence_over_int():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[IndexAndIntLike()] == version_info[1]
    assert version_info[IndexAndIntLike()] == 2


@pytest.mark.parametrize("value", [-1, -2, -5])
def test_version_info_index_protocol_negative_index_raises(value):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[IndexLike(value)]


@pytest.mark.parametrize("value", [3, 4, 5])
def test_version_info_index_protocol_out_of_range_raises(value):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[IndexLike(value)]


def test_version_info_index_rejects_non_indexable_types():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[IntOnly()]
    with pytest.raises(TypeError):
        version_info[1.5]
    with pytest.raises(TypeError):
        version_info["1"]


@pytest.mark.parametrize(
    "slice_object, expected",
    [
        # start/stop implementing __index__ behave like the same int bounds
        (slice(IndexLike(0), IndexLike(3)), (1, 2, 3)),
        (slice(IndexLike(3), IndexLike(5)), ("rc.0", "build.0")),
        # step is preserved as-is
        (slice(IndexLike(0), IndexLike(5), 2), (1, 3, "build.0")),
        # default start (None) with __index__ stop and a custom step
        (slice(None, IndexLike(5), 2), (1, 3, "build.0")),
        # default stop (None) with __index__ start
        (slice(IndexLike(0), None), (1, 2, 3, "rc.0", "build.0")),
        # single-element slice returns a scalar, not a tuple
        (slice(IndexLike(1), IndexLike(2)), 2),
        # negative step is preserved while __index__ bounds are normalized
        (slice(IndexLike(5), IndexLike(0), -2), ("build.0", 3)),
        # __index__ takes precedence over __int__ for a slice bound
        (slice(IndexAndIntLike(), IndexLike(3)), (2, 3)),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_protocol(
    slice_object, expected
):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[slice_object] == expected


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(IndexLike(-1), IndexLike(3)),
        slice(IndexLike(0), IndexLike(-1)),
        slice(IndexLike(-2), None),
        slice(None, IndexLike(-2)),
    ],
)
def test_version_info_slice_index_protocol_negative_bound_raises(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


@pytest.mark.parametrize(
    "slice_object",
    [
        # A __int__-only object as start/stop must not be coerced to an int.
        slice(IntOnly(), 2),
        slice(0, IntOnly()),
        slice(IntOnly(), None),
        slice(None, IntOnly()),
        # Other non-index types as start/stop must also raise TypeError.
        slice(1.5, 2),
        slice(0, 1.5),
        slice("0", 2),
        slice(0, "2"),
    ],
)
def test_version_info_slice_rejects_non_indexable_bounds(slice_object):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice_object]

