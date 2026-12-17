import importlib.util
import json
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location('case_probe', sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
probe = module.UserDirsProbe()
cases = []
for ending_name, ending in [('lf', b'\n'), ('crlf', b'\r\n')]:
    for prefix, expected in [(b'/data/Docs', '/data/Docs'), (b'$HOME/Docs', '/benchhome/Docs')]:
        cases.append((ending_name+'_line_end', prefix.decode()+' '+ending_name,
                      b'XDG_DOWNLOAD_DIR='+prefix+b'\\'+ending,
                      (expected, '/benchhome/Documents')))
for prefix, expected in [(b'/data/Docs', '/data/Docs\\'), (b'$HOME/Docs', '/benchhome/Docs\\')]:
    cases.append(('actual_eof', prefix.decode(), b'XDG_DOWNLOAD_DIR='+prefix+b'\\',
                  (expected, '/benchhome/Documents')))
cases += [
    ('parser_compat', 'separate records after trailing backslash',
     b'XDG_DOWNLOAD_DIR=/data/Docs\\\nXDG_DOCUMENTS_DIR="$HOME/Work Space"\n',
     ('/data/Docs', '/benchhome/Work Space')),
    ('parser_compat', 'double quoted internal escapes',
     b'XDG_DOWNLOAD_DIR="$HOME/a\\\\b\\$c\\\"d"\n',
     ('/benchhome/a\\b$c"d', '/benchhome/Documents')),
    ('parser_compat', 'unquoted internal escapes',
     b'XDG_DOWNLOAD_DIR=/data/My\\ Files/a\\\\b\\#c\\$d\n',
     ('/data/My Files/a\\b#c$d', '/benchhome/Documents')),
    ('parser_compat', 'other variables remain literal in absolute path',
     b'XDG_DOWNLOAD_DIR="/data/$OTHER/$HOMEWORK"\n',
     ('/data/$OTHER/$HOMEWORK', '/benchhome/Documents')),
    ('parser_compat', 'other variable prefix rejected',
     b'XDG_DOWNLOAD_DIR="$OTHER/Docs"\n',
     ('/benchhome/Downloads', '/benchhome/Documents')),
    ('parser_compat', 'last valid same key assignment and invalid later entry',
     b'XDG_DOWNLOAD_DIR=/old\nXDG_DOWNLOAD_DIR=$HOME/New\nXDG_DOWNLOAD_DIR=relative\nXDG_DOWNLOAD_DIR="$HOME/broken\n',
     ('/benchhome/New', '/benchhome/Documents')),
]
results = []
for requirement, label, raw, expected in cases:
    actual = probe.load(raw)
    results.append({'requirement_id': requirement, 'case': label,
                    'input_hex': raw.hex(), 'expected': list(expected),
                    'actual': list(actual), 'status': 'passed' if actual == expected else 'failed'})
print(json.dumps({'source_root': str(Path.cwd()/'src'), 'temporary_home_and_xdg': True,
                  'results': results}, indent=2, ensure_ascii=False))
sys.exit(0 if all(r['status']=='passed' for r in results) else 1)
