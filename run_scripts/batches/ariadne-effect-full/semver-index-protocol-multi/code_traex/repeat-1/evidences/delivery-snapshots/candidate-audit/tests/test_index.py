import pytest

from semver import Version


class IndexType:
    """Integer-like index object exposing the ``__index__`` protocol."""

    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


class IntOnly:
    """Integer-like object exposing only ``__int__``, not ``__index__``."""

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
        ("1.2.3-rc.0+build.0", 0, 1),
        ("1.2.3-rc.0+build.0", 1, 2),
        ("1.2.3-rc.0+build.0", 2, 3),
        ("1.2.3-rc.0+build.0", 3, "rc.0"),
        ("1.2.3-rc.0+build.0", 4, "build.0"),
        ("1.2.3-rc.0", 3, "rc.0"),
        ("1.2.3", 2, 3),
    ],
)
def test_version_info_should_be_accessed_with_index_protocol(version, index, expected):
    version_info = Version.parse(version)
    assert version_info[IndexType(index)] == expected


def test_version_info_index_protocol_matches_plain_int():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    for index in range(5):
        assert version_info[IndexType(index)] == version_info[index]


@pytest.mark.parametrize("index", [-1, -2])
def test_version_info_should_throw_index_error_when_negative_index_protocol(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[IndexType(index)]


@pytest.mark.parametrize("index", [3, 4, 5])
def test_version_info_index_protocol_should_throw_index_error_when_out_of_range(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[IndexType(index)]


@pytest.mark.parametrize(
    "version, slice_object, expected",
    [
        # Both start and stop implement __index__
        ("1.2.3-rc.0+build.0", slice(IndexType(1), IndexType(4)), (2, 3, "rc.0")),
        # Mixed __index__ / plain int forms
        ("1.2.3-rc.0+build.0", slice(IndexType(0), 4), (1, 2, 3, "rc.0")),
        ("1.2.3-rc.0+build.0", slice(0, IndexType(4)), (1, 2, 3, "rc.0")),
        ("1.2.3-rc.0+build.0", slice(IndexType(0), IndexType(5)), (1, 2, 3, "rc.0", "build.0")),
        # Default (None) start/stop combined with __index__
        ("1.2.3-rc.0+build.0", slice(IndexType(1), None), (2, 3, "rc.0", "build.0")),
        ("1.2.3-rc.0+build.0", slice(None, IndexType(3)), (1, 2, 3)),
        # Step is preserved, including negative step
        ("1.2.3-rc.0+build.0", slice(IndexType(0), IndexType(5), 2), (1, 3, "build.0")),
        ("1.2.3-rc.0+build.0", slice(IndexType(5), IndexType(0), -2), ("build.0", 3)),
        # Single-element return rules
        ("1.2.3-rc.0+build.0", slice(IndexType(1), IndexType(2)), 2),
        ("1.2.3-rc.0+build.0", slice(IndexType(0), IndexType(3)), (1, 2, 3)),
    ],
)
def test_version_info_should_be_accessed_with_slice_index_protocol(
    version, slice_object, expected
):
    version_info = Version.parse(version)
    assert version_info[slice_object] == expected


def test_version_info_slice_index_protocol_matches_plain_int():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    for start, stop, step in [
        (0, 5, None),
        (1, 4, None),
        (0, 5, 2),
        (5, 0, -2),
    ]:
        assert (
            version_info[slice(IndexType(start), IndexType(stop), step)]
            == version_info[slice(start, stop, step)]
        )


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", slice(IndexType(-1), 2)),
        ("1.2.3", slice(2, IndexType(-1))),
        ("1.2.3", slice(IndexType(-1), IndexType(-2))),
    ],
)
def test_version_info_should_throw_index_error_when_negative_slice_index_protocol(
    version, index
):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[index]


@pytest.mark.parametrize(
    "index",
    [
        IntOnly(1),
        "x",
        1.5,
        None,
    ],
)
def test_version_info_should_throw_type_error_for_non_index_types(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "slice_object",
    [
        slice(IntOnly(0), 2),
        slice(0, IntOnly(2)),
        slice(IntOnly(1), IntOnly(2)),
        slice("x", 2),
        slice(0, "x"),
        slice(0, 1.5),
        slice(1.5, 2),
        slice(None, 1.5),
    ],
)
def test_version_info_should_throw_type_error_for_non_index_slice_boundaries(
    slice_object,
):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[slice_object]
