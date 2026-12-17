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


class IndexLike:
    """An object that only implements ``__index__`` for the indexing protocol."""

    def __init__(self, value):
        self._value = value

    def __index__(self):
        return self._value


class IndexAndIntLike:
    """Implements both ``__index__`` and ``__int__`` with different results."""

    def __index__(self):
        return 1

    def __int__(self):
        return 0


class IntOnlyLike:
    """Implements ``__int__`` but not ``__index__``, so it is not indexable."""

    def __init__(self, value):
        self._value = value

    def __int__(self):
        return self._value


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
def test_version_info_should_be_accessed_with_index_like_object(index, expected):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[IndexLike(index)] == expected


def test_version_info_should_prefer_index_protocol_over_int():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    # ``__index__`` returns 1 (the minor part) while ``__int__`` returns 0
    # (the major part); the indexing protocol must win.
    assert version_info[IndexAndIntLike()] == version_info[1] == 2


@pytest.mark.parametrize("index", [-1, -2, -5])
def test_version_info_should_throw_index_error_when_negative_index_like(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[IndexLike(index)]


@pytest.mark.parametrize("index", [5, 6, 100])
def test_version_info_should_throw_index_error_when_index_like_undefined(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[IndexLike(index)]


@pytest.mark.parametrize(
    "slice_object, expected",
    [
        (slice(IndexLike(0), IndexLike(2)), (1, 2)),
        (slice(IndexLike(0), 2), (1, 2)),
        (slice(0, IndexLike(2)), (1, 2)),
        (slice(IndexLike(3), IndexLike(5)), ("rc.0", "build.0")),
        (slice(IndexLike(0), None), (1, 2, 3, "rc.0", "build.0")),
        (slice(None, IndexLike(5), 2), (1, 3, "build.0")),
        (slice(IndexLike(5), IndexLike(0), -2), ("build.0", 3)),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_like_bounds(
    slice_object, expected
):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[slice_object] == expected


def test_version_info_slice_index_like_single_element_returns_scalar():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[slice(IndexLike(1), IndexLike(2))] == 2


def test_version_info_slice_bounds_prefer_index_protocol_over_int():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    # ``__index__`` returns 1 (the minor part) while ``__int__`` returns 0
    # (the major part); the indexing protocol must win for slice bounds too.
    assert (
        version_info[slice(IndexAndIntLike(), IndexLike(2))]
        == version_info[slice(1, 2)]
        == 2
    )


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(IndexLike(-1), IndexLike(2)),
        slice(IndexLike(0), IndexLike(-1)),
        slice(IndexLike(-2), IndexLike(-1)),
    ],
)
def test_version_info_should_throw_index_error_when_negative_slice_index_like(
    slice_object,
):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


@pytest.mark.parametrize(
    "index",
    [
        IntOnlyLike(1),
        "1",
        1.0,
        [0],
        {"a": 1},
    ],
)
def test_version_info_should_throw_type_error_when_non_index_type(index):
    # Objects that only implement ``__int__`` (without ``__index__``) and other
    # non-index types must be rejected by the standard indexing protocol with
    # TypeError instead of being converted or returning a version part.
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(IntOnlyLike(0), 2),
        slice(0, IntOnlyLike(2)),
        slice("1", 2),
        slice(0, "1"),
        slice(1.0, 2),
        slice(0, 1.0),
        slice([0], 2),
        slice(0, [0]),
        slice({"a": 1}, 2),
        slice(0, {"a": 1}),
    ],
)
def test_version_info_should_throw_type_error_when_non_index_slice_bounds(
    slice_object,
):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(TypeError):
        version_info[slice_object]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(-1, None),
        slice(None, -1),
        slice(IndexLike(-1), None),
        slice(None, IndexLike(-1)),
    ],
)
def test_version_info_should_throw_index_error_when_negative_slice_bound_with_default(
    slice_object,
):
    # A negative slice bound stays invalid even when the other bound is the
    # default (None): no negative wraparound is applied.
    version_info = Version.parse("1.2.3-rc.0+build.0")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(IndexLike(3), IndexLike(4)),
        slice(IndexLike(4), IndexLike(5)),
    ],
)
def test_version_info_should_throw_index_error_when_index_like_slice_undefined(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[slice_object]

