import os.path
import pathlib

import pytest


from boltons import fileutils
from boltons.fileutils import FilePerms, iter_find_files
from boltons.strutils import removeprefix


BOLTONS_PATH = os.path.dirname(os.path.abspath(fileutils.__file__))


def test_fileperms():
    up = FilePerms()
    up.other = ''
    up.user = 'xrw'
    up.group = 'rrrwx'
    try:
        up.other = 'nope'
    except ValueError:
        # correctly raised ValueError on invalid chars
        pass

    assert repr(up) == "FilePerms(user='rwx', group='rwx', other='')"
    assert up.user == 'rwx'
    assert oct(int(up)) == '0o770'

    assert int(FilePerms()) == 0


def test_fileperms_from_int_leading_zero_groups():
    assert int(FilePerms.from_int(0o007)) == 0o007
    assert FilePerms.from_int(0o070).group == 'rwx'
    assert FilePerms.from_int(0o070).user == ''


def test_fileperms_revoke():
    fp = FilePerms(user='rw', other='r')
    fp.other = ''
    assert int(fp) == 0o600
    fp.user = 'r'
    assert int(fp) == 0o400


class _FlushFailingFile:
    def __init__(self, f):
        self.f = f

    def write(self, data):
        return self.f.write(data)

    def fileno(self):
        return self.f.fileno()

    def flush(self):
        raise OSError('simulated flush failure')

    def close(self):
        self.f.close()


class _FlushFailingSaver(fileutils.AtomicSaver):
    def _open_part_file(self):
        super()._open_part_file()
        self.real_part_file = self.part_file
        self.part_file = _FlushFailingFile(self.real_part_file)


def test_atomicsaver_flush_failure_cleans_up(tmp_path):
    dest = tmp_path / 'output.bin'
    saver = _FlushFailingSaver(str(dest))
    try:
        with saver as f:
            f.write(b'data')
    except OSError as e:
        assert 'simulated flush failure' in str(e)
    else:
        raise AssertionError('expected OSError from flush')
    assert saver.real_part_file.closed
    assert not os.path.exists(saver.part_path)
    assert not dest.exists()



def test_atomicsaver_pathlike(tmp_path):
    dest = tmp_path / 'output.bin'
    with fileutils.AtomicSaver(dest) as f:
        f.write(b'pathlike works')
    assert dest.read_bytes() == b'pathlike works'


def test_iter_find_files_pathlike():
    boltons_path = pathlib.Path(BOLTONS_PATH)
    results = list(iter_find_files(boltons_path, patterns=['*.py']))
    basenames = [os.path.basename(p) for p in results]
    assert 'fileutils.py' in basenames


def test_iter_find_files():
    def _to_baseless_list(paths):
        return [removeprefix(p, BOLTONS_PATH).lstrip(os.path.sep) for p in paths]

    assert 'fileutils.py' in _to_baseless_list(iter_find_files(BOLTONS_PATH, patterns=['*.py']))

    boltons_parent = os.path.dirname(BOLTONS_PATH)
    assert 'fileutils.py' in _to_baseless_list(iter_find_files(boltons_parent, patterns=['*.py']))
    assert 'fileutils.py' not in _to_baseless_list(iter_find_files(boltons_parent, patterns=['*.py'], max_depth=0))


def test_iter_find_files_trailing_sep(tmp_path):
    sub2 = tmp_path / 'sub' / 'sub2'
    sub2.mkdir(parents=True)
    for path in (tmp_path / 'a.txt', tmp_path / 'sub' / 'b.txt', sub2 / 'c.txt'):
        path.write_text('x')

    def _names(directory):
        return sorted(os.path.basename(p) for p in
                      iter_find_files(directory, '*.txt', max_depth=1))

    assert _names(str(tmp_path)) == ['a.txt', 'b.txt']
    assert _names(str(tmp_path) + os.path.sep) == ['a.txt', 'b.txt']


def test_rotate_file_no_rotation(tmp_path):
    file_path = tmp_path / 'test_file.txt'
    fileutils.rotate_file(file_path)
    assert not file_path.exists()


def test_rotate_file_one_rotation(tmp_path):
    file_path = tmp_path / 'test_file.txt'
    file_path.write_text('test content')
    assert file_path.exists()

    fileutils.rotate_file(file_path)
    assert not file_path.exists()
    assert (tmp_path / 'test_file.1.txt').exists()


def test_rotate_file_full_rotation(tmp_path):
    file_path = tmp_path / 'test_file.txt'
    file_path.write_text('test content 0')
    for i in range(1, 5):
        cur_path = tmp_path / f'test_file.{i}.txt'
        cur_path.write_text(f'test content {i}')
        assert cur_path.exists()

    fileutils.rotate_file(file_path, keep=5)
    assert not file_path.exists()

    for i in range(1, 5):
        cur_path = tmp_path / f'test_file.{i}.txt'
        assert cur_path.read_text() == f'test content {i-1}'

    assert (tmp_path / 'test_file.5.txt').read_text() == 'test content 4'


def test_rotate_file_full_rotation_no_ext(tmp_path):
    file_path = tmp_path / 'test_file'
    file_path.write_text('test content 0')
    for i in range(1, 5):
        cur_path = tmp_path / f'test_file.{i}'
        cur_path.write_text(f'test content {i}')
        assert cur_path.exists()

    fileutils.rotate_file(file_path, keep=5)
    assert not file_path.exists()

    for i in range(1, 5):
        cur_path = tmp_path / f'test_file.{i}'
        assert cur_path.read_text() == f'test content {i-1}'

    assert (tmp_path / 'test_file.5').read_text() == 'test content 4'


def test_rotate_file_full_window_keep(tmp_path):
    file_path = tmp_path / 'app.log'
    file_path.write_text('content 0')
    for i in range(1, 6):
        (tmp_path / f'app.{i}.log').write_text(f'content {i}')

    fileutils.rotate_file(file_path, keep=5)
    assert not file_path.exists()

    # the newest backup is the previous active file, older ones shift up one
    assert (tmp_path / 'app.1.log').read_text() == 'content 0'
    for i in range(2, 6):
        assert (tmp_path / f'app.{i}.log').read_text() == f'content {i - 1}'

    # all five backups are retained; nothing beyond the window is removed
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        'app.1.log', 'app.2.log', 'app.3.log', 'app.4.log', 'app.5.log']


def test_rotate_file_keep_one_multiple_rotations(tmp_path):
    file_path = tmp_path / 'app.log'
    backup = tmp_path / 'app.1.log'

    file_path.write_text('A')
    fileutils.rotate_file(file_path, keep=1)
    assert not file_path.exists()
    assert backup.read_text() == 'A'

    file_path.write_text('B')
    fileutils.rotate_file(file_path, keep=1)
    assert not file_path.exists()
    assert backup.read_text() == 'B'

    # exactly one, current backup remains after repeated rotations
    assert sorted(p.name for p in tmp_path.iterdir()) == ['app.1.log']


def test_rotate_file_sparse_backups(tmp_path):
    file_path = tmp_path / 'app.log'
    file_path.write_text('content 0')
    (tmp_path / 'app.3.log').write_text('content 3')

    fileutils.rotate_file(file_path, keep=5)
    assert not file_path.exists()

    # existing generations shift up one; the gap is not filled in
    assert (tmp_path / 'app.1.log').read_text() == 'content 0'
    assert (tmp_path / 'app.4.log').read_text() == 'content 3'
    assert not (tmp_path / 'app.2.log').exists()
    assert not (tmp_path / 'app.3.log').exists()
    assert not (tmp_path / 'app.5.log').exists()


def test_rotate_file_extension_numbering(tmp_path):
    # with an extension the number is inserted before the extension
    log_path = tmp_path / 'app.log'
    log_path.write_text('log content')
    fileutils.rotate_file(log_path, keep=1)
    assert not log_path.exists()
    assert (tmp_path / 'app.1.log').read_text() == 'log content'

    # without an extension the number is appended to the root
    bare_path = tmp_path / 'app'
    bare_path.write_text('bare content')
    fileutils.rotate_file(bare_path, keep=1)
    assert not bare_path.exists()
    assert (tmp_path / 'app.1').read_text() == 'bare content'


def test_rotate_file_keep_zero_raises(tmp_path):
    file_path = tmp_path / 'app.log'
    file_path.write_text('content')
    backup = tmp_path / 'app.1.log'
    backup.write_text('old backup')

    before = sorted(p.name for p in tmp_path.iterdir())
    with pytest.raises(ValueError):
        fileutils.rotate_file(file_path, keep=0)

    # keep=0 must not create, move, or delete any file
    assert file_path.read_text() == 'content'
    assert backup.read_text() == 'old backup'
    assert sorted(p.name for p in tmp_path.iterdir()) == before

