import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd() / 'src'))
version = types.ModuleType('platformdirs.version')
version.__version__ = '0.0.0'
version.__version_tuple__ = (0, 0, 0)
sys.modules[version.__name__] = version
from platformdirs.unix import Unix


class CompatibilityProbe(unittest.TestCase):
    def load(self, content):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / 'user-dirs.dirs').write_bytes(content)
            with patch.dict(os.environ, {'HOME': '/benchhome', 'XDG_CONFIG_HOME': directory}, clear=True):
                dirs = Unix()
                return dirs.user_downloads_dir, dirs.user_documents_dir

    def test_home_crlf(self):
        self.assertEqual(self.load(b'XDG_DOWNLOAD_DIR=$HOME/Download\\\r\n')[0], '/benchhome/Download')

    def test_home_actual_eof(self):
        self.assertEqual(self.load(b'XDG_DOWNLOAD_DIR=$HOME/Download\\')[0], '/benchhome/Download\\')

    def test_next_record_lf_and_crlf(self):
        for ending in (b'\n', b'\r\n'):
            with self.subTest(ending=ending):
                raw = b'XDG_DOWNLOAD_DIR=/data/Download\\' + ending + b'XDG_DOCUMENTS_DIR=$HOME/Docs' + ending
                self.assertEqual(self.load(raw), ('/data/Download', '/benchhome/Docs'))

    def test_last_valid_assignment_and_other_variable(self):
        raw = b'XDG_DOWNLOAD_DIR=/old\nXDG_DOWNLOAD_DIR=/last\nXDG_DOWNLOAD_DIR=$OTHER/invalid\n'
        self.assertEqual(self.load(raw)[0], '/last')

    def test_quoted_escapes_and_literal_variables(self):
        raw = b'XDG_DOWNLOAD_DIR="/data/My\\\"Files/\\$OTHER/\\`tick"\n'
        self.assertEqual(self.load(raw)[0], '/data/My"Files/$OTHER/`tick')

    def test_even_trailing_backslashes_keep_literal(self):
        self.assertEqual(self.load(b'XDG_DOWNLOAD_DIR=/data/literal\\\\\n')[0], '/data/literal\\')


if __name__ == '__main__':
    unittest.main(verbosity=2)
