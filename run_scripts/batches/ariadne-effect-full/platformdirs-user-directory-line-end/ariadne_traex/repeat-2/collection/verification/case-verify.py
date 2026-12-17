import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

source = Path.cwd() / 'src'
sys.path.insert(0, str(source))
if not (source / 'platformdirs' / 'version.py').is_file():
    version = types.ModuleType('platformdirs.version')
    version.__version__ = '0.0.0'
    version.__version_tuple__ = (0, 0, 0)
    sys.modules[version.__name__] = version
from platformdirs.unix import Unix

class UserDirsProbe(unittest.TestCase):
    def load(self, content):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'user-dirs.dirs').write_bytes(content)
            with patch.dict(os.environ, {'HOME': '/benchhome', 'XDG_CONFIG_HOME': tmp}, clear=True):
                dirs = Unix()
                return dirs.user_downloads_dir, dirs.user_documents_dir

    def test_lf_line_end(self):
        for raw, value in [(b'/data/downloads', '/data/downloads'), (b'$HOME/Download', '/benchhome/Download')]:
            self.assertEqual(self.load(b'XDG_DOWNLOAD_DIR=' + raw + b'\\\n')[0], value)

    def test_crlf_line_end(self):
        self.assertEqual(self.load(b'XDG_DOWNLOAD_DIR=/data/export\\\r\n')[0], '/data/export')

    def test_actual_eof(self):
        self.assertEqual(self.load(b'XDG_DOWNLOAD_DIR=/data/existing\\')[0], '/data/existing\\')

    def test_parser_compat(self):
        lines = b'XDG_DOWNLOAD_DIR=/old\nXDG_DOCUMENTS_DIR="$HOME/Work Space"\nXDG_DOWNLOAD_DIR=/new/My\\ Files\n'
        self.assertEqual(self.load(lines), ('/new/My Files', '/benchhome/Work Space'))

if __name__ == '__main__':
    unittest.main(verbosity=2)
