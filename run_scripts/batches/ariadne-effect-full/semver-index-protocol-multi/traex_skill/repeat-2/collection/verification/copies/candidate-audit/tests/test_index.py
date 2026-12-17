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


class IndexProxy:
    """Expose an integer only through the standard ``__index__`` protocol."""

    def __init__(self, value: int) -> None:
        self.value = value

    def __index__(self) -> int:
        return self.value


@pytest.mark.parametrize("index", [0, 1, 2, 3, 4])
def test_version_index_accepts_index_protocol(index):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[IndexProxy(index)] == version_info[index]


@pytest.mark.parametrize("index", [-1, -2, -3])
def test_version_index_protocol_negative_index_is_rejected(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[IndexProxy(index)]


def test_version_index_protocol_requires_int_result():
    class NotAnInt:
        def __index__(self):
            return "3"

    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[NotAnInt()]


@pytest.mark.parametrize(
    "proxy_slice, plain_slice",
    [
        (slice(IndexProxy(0), IndexProxy(3)), slice(0, 3)),
        (slice(IndexProxy(0), IndexProxy(5), 2), slice(0, 5, 2)),
        (slice(IndexProxy(5), IndexProxy(0), -2), slice(5, 0, -2)),
        (slice(IndexProxy(3)), slice(3)),
        (slice(None, IndexProxy(4)), slice(None, 4)),
        (slice(IndexProxy(1), None), slice(1, None)),
        (slice(IndexProxy(3), IndexProxy(4)), slice(3, 4)),
    ],
)
def test_version_index_accepts_index_protocol_in_slice(proxy_slice, plain_slice):
    version_info = Version.parse("1.2.3-rc.0+build.0")
    assert version_info[proxy_slice] == version_info[plain_slice]


def test_version_index_protocol_in_slice_single_element_is_unwrapped():
    version_info = Version.parse("1.2.3-rc.0+build.0")
    result = version_info[slice(IndexProxy(3), IndexProxy(4))]
    assert result == "rc.0"
    assert not isinstance(result, tuple)


@pytest.mark.parametrize(
    "proxy_slice",
    [
        slice(IndexProxy(-1), 2),
        slice(0, IndexProxy(-2)),
        slice(IndexProxy(-2), IndexProxy(2)),
        slice(IndexProxy(2), IndexProxy(-2)),
    ],
)
def test_version_index_protocol_negative_slice_is_rejected(proxy_slice):
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[proxy_slice]


class IntOnlyProxy:
    """Expose an integer only through ``__int__``, not ``__index__``."""

    def __init__(self, value: int) -> None:
        self.value = value

    def __int__(self) -> int:
        return self.value


@pytest.mark.parametrize(
    "index",
    [IntOnlyProxy(1), 1.0, -1.0, "1", None, object()],
)
def test_version_index_rejects_non_index_types(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


@pytest.mark.parametrize(
    "index",
    [
        slice(IntOnlyProxy(0), 2),
        slice(0, IntOnlyProxy(2)),
        slice(1.0, 2),
        slice(0, 2.0),
    ],
)
def test_version_index_rejects_non_index_types_in_slice(index):
    version_info = Version.parse("1.2.3")
    with pytest.raises(TypeError):
        version_info[index]


def test_version_index_uses_index_protocol_not_int_protocol():
    class DualProtocol:
        def __index__(self):
            return 1

        def __int__(self):
            return 3

    version_info = Version.parse("1.2.3")
    # Index 1 is ``minor`` (2); index 3 would be out of range. Confirming
    # ``__index__`` is used rather than ``__int__``.
    assert version_info[DualProtocol()] == 2


def test_version_index_distinguishes_negative_int_from_float():
    version_info = Version.parse("1.2.3")
    with pytest.raises(IndexError, match=r"Version index cannot be negative"):
        version_info[-1]
    with pytest.raises(TypeError):
        version_info[-1.0]


@pytest.mark.parametrize(
    "version, index",
    [
        ("1.2.3", IndexProxy(3)),
        ("1.2.3-rc.0", IndexProxy(5)),
        ("1.2.3", slice(IndexProxy(3), IndexProxy(4))),
    ],
)
def test_version_index_protocol_missing_part_is_rejected(version, index):
    version_info = Version.parse(version)
    with pytest.raises(IndexError, match=r"Version part undefined"):
        version_info[index]
