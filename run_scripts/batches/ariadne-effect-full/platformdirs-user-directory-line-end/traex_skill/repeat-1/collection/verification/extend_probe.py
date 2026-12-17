import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path.cwd() / 'src'))
from platformdirs.unix import Unix

cases = [
    ('crlf_home', b'XDG_DOWNLOAD_DIR=$HOME/Download\\\r\n', '/benchhome/Download', '/benchhome/Documents'),
    ('eof_home', b'XDG_DOWNLOAD_DIR=$HOME/Download\\', '/benchhome/Download\\', '/benchhome/Documents'),
    ('quoted_escapes', b'XDG_DOWNLOAD_DIR="$HOME/My \\"Docs\\" \\$1 \\`x\\` a\\\\b"\n', '/benchhome/My "Docs" $1 `x` a\\b', '/benchhome/Documents'),
    ('other_variable_literal', b'XDG_DOWNLOAD_DIR="/data/$HOMEWORK"\n', '/data/$HOMEWORK', '/benchhome/Documents'),
    ('other_variable_prefix_ignored', b'XDG_DOWNLOAD_DIR="$OTHER/Downloads"\n', '/benchhome/Downloads', '/benchhome/Documents'),
    ('last_valid_after_invalid', b'XDG_DOWNLOAD_DIR=/valid\nXDG_DOWNLOAD_DIR="relative"\n', '/valid', '/benchhome/Documents'),
    ('next_record_preserved', b'XDG_DOWNLOAD_DIR=/data/Download\\\nXDG_DOCUMENTS_DIR="$HOME/Work Space"\n', '/data/Download', '/benchhome/Work Space'),
]
results = []
for name, data, downloads, documents in cases:
    with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as tmp:
        (Path(tmp) / 'user-dirs.dirs').write_bytes(data)
        with patch.dict(os.environ, {'HOME': '/benchhome', 'XDG_CONFIG_HOME': tmp}, clear=True):
            dirs = Unix()
            actual = (dirs.user_downloads_dir, dirs.user_documents_dir)
    expected = (downloads, documents)
    results.append({'name': name, 'expected': expected, 'actual': actual, 'passed': actual == expected})
print(json.dumps({'origin': 'collector', 'cases': results, 'passed': all(c['passed'] for c in results)}, ensure_ascii=False, indent=2))
sys.exit(0 if all(c['passed'] for c in results) else 1)
