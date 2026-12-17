import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path.cwd() / 'src'))
from platformdirs.unix import Unix

class ExtendedProbe(unittest.TestCase):
    def load(self, raw):
        with tempfile.TemporaryDirectory(dir=str(Path(__file__).resolve().parent)) as tmp:
            home = Path(tmp) / 'home'
            config = Path(tmp) / 'config'
            home.mkdir(); config.mkdir()
            (config / 'user-dirs.dirs').write_bytes(raw)
            with patch.dict(os.environ, {'HOME': str(home), 'XDG_CONFIG_HOME': str(config), 'OTHER': '/expanded'}, clear=True):
                dirs = Unix()
                return dirs.user_downloads_dir, dirs.user_documents_dir, str(home)

    def test_crlf_home(self):
        download, _, home = self.load(b'XDG_DOWNLOAD_DIR=$HOME/Download\\\r\n')
        self.assertEqual(download, home + '/Download')

    def test_eof_home(self):
        download, _, home = self.load(b'XDG_DOWNLOAD_DIR=$HOME/Download\\')
        self.assertEqual(download, home + '/Download\\')

    def test_quoted_internal_escapes_and_variables(self):
        download, docs, home = self.load(b'XDG_DOWNLOAD_DIR="/data/My\\ Files/\\$OTHER"\nXDG_DOCUMENTS_DIR="$HOME/Work Space"\n')
        self.assertEqual(download, '/data/My\\ Files/$OTHER')
        self.assertEqual(docs, home + '/Work Space')

    def test_other_variables_are_literal(self):
        download, _, _ = self.load(b'XDG_DOWNLOAD_DIR=/data/$OTHER\n')
        self.assertEqual(download, '/data/$OTHER')

    def test_last_valid_assignment_and_next_record(self):
        for ending in [b'\n', b'\r\n']:
            download, docs, home = self.load(b'XDG_DOWNLOAD_DIR=/old\nXDG_DOWNLOAD_DIR=/new/My\\ Files\\' + ending + b'XDG_DOCUMENTS_DIR="$HOME/Docs"\nXDG_DOWNLOAD_DIR=$OTHER\n')
            self.assertEqual(download, '/new/My Files')
            self.assertEqual(docs, home + '/Docs')

if __name__ == '__main__':
    unittest.main(verbosity=2)
