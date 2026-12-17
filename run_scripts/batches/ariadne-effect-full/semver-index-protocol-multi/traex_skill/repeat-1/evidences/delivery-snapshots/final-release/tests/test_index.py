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


class IndexProtocol:
    """An object that implements the standard ``__index__`` protocol."""

    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


class IntOnly:
    """An object that only implements ``__int__``, not ``__index__``."""

    def __int__(self):
        return 3


class IntAndIndex(IntOnly):
    """An object that implements both ``__int__`` and ``__index__``."""

    def __index__(self):
        return 1


@pytest.mark.parametrize(
    "version, index, expected",
    [
        ("1.2.3-rc.0+build.0", 0, 1),
        ("1.2.3-rc.0+build.0", 1, 2),
        ("1.2.3-rc.0+build.0", 2, 3),
        ("1.2.3-rc.0+build.0", 3, "rc.0"),
        ("1.2.3-rc.0+build.0", 4, "build.0"),
        ("1.2.3-rc.0", 0, 1),
        ("1.2.3-rc.0", 3, "rc.0"),
        ("1.2.3", 0, 1),
        ("1.2.3", 2, 3),
    ],
)
def test_version_info_should_be_accessed_with_index_protocol(version, index, expected):
    version_info = Version.parse(version)
    assert version_info[IndexProtocol(index)] == expected


@pytest.mark.parametrize("index", [-1, -2])
def test_version_info_should_throw_index_error_for_negative_index_protocol(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[IndexProtocol(index)]


@pytest.mark.parametrize("index", [1.0, "0", None])
def test_version_info_should_throw_type_error_for_non_index(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        ("1.2.3-rc.0+build.0", slice(IndexProtocol(0), IndexProtocol(5)),
         (1, 2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(IndexProtocol(0), IndexProtocol(3)), (1, 2, 3)),
        ("1.2.3-rc.0+build.0", slice(IndexProtocol(3), IndexProtocol(5)),
         ("rc.0", "build.0")),
        ("1.2.3-rc.0", slice(IndexProtocol(0), IndexProtocol(4)), (1, 2, 3, "rc.0")),
        ("1.2.3", slice(IndexProtocol(0), IndexProtocol(10)), (1, 2, 3)),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_protocol(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    assert version_info[slice_object] == expected


@pytest.mark.parametrize(
    "slice_object, expected",
    [
        (slice(None, IndexProtocol(3)), (1, 2, 3)),
        (slice(IndexProtocol(0), None), (1, 2, 3, "rc.0", "build.0")),
        (slice(IndexProtocol(0), IndexProtocol(5), IndexProtocol(2)),
         (1, 3, "build.0")),
        (slice(None, IndexProtocol(5), IndexProtocol(2)), (1, 3, "build.0")),
    ],
)
def test_version_info_slice_index_protocol_preserves_defaults_and_step(
    slice_object, expected
):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[slice_object] == expected


def test_version_info_slice_index_protocol_returns_single_part():
    version_info = Version.parse("1.2.3")
    assert version_info[slice(IndexProtocol(1), IndexProtocol(2))] == 2


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(IndexProtocol(-1), 2),
        slice(0, IndexProtocol(-2)),
        slice(IndexProtocol(-2), IndexProtocol(-2)),
    ],
)
def test_version_info_should_throw_index_error_for_negative_slice_index_protocol(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[slice_object]


def test_version_info_should_throw_type_error_for_int_only_index():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[IntOnly()]


def test_version_info_should_throw_type_error_for_int_only_slice_bound():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice(IntOnly(), 2)]


def test_version_info_index_protocol_takes_precedence_over_int():
    version_info = Version.parse("1.2.3")
    # __index__ returns 1 (minor), while __int__ returns 3 (missing part)
    assert version_info[IntAndIndex()] == 2


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", 3),
        ("1.2.3", 4),
        ("1.2.3-rc.0", 5),
    ],
)
def test_version_info_should_throw_index_error_for_missing_part_with_index_protocol(
    version, index
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[IndexProtocol(index)]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(IndexProtocol(3), IndexProtocol(4)),
        slice(IndexProtocol(5), IndexProtocol(6)),
    ],
)
def test_version_info_should_throw_index_error_for_missing_part_with_slice_protocol(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[slice_object]


# Regression: __getitem__ must honor the standard indexing protocol for
# custom index objects and slices, and reject objects that only provide
# __int__ instead of __index__.


def test_getitem_regression_custom_index_matches_plain_int():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    for index in range(5):
        assert version_info[IndexProtocol(index)] == version_info[index]


def test_getitem_regression_custom_slice_matches_plain_int_slice():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[slice(IndexProtocol(0), IndexProtocol(5))] == version_info[0:5]
    assert (
        version_info[slice(IndexProtocol(0), IndexProtocol(5), IndexProtocol(2))]
        == version_info[0:5:2]
    )
    assert version_info[slice(None, IndexProtocol(3))] == version_info[:3]
    assert version_info[slice(IndexProtocol(0), None)] == version_info[0:]


def test_getitem_regression_int_only_object_is_rejected():
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[IntOnly()]
    with pytest.raises(TypeError):
        version_info[slice(IntOnly(), 2)]
