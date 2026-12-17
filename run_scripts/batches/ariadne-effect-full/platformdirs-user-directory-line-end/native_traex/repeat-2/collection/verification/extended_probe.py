"""Independent checks for compatibility details beyond the case's four probes."""
import json
import runpy
import sys

probe = runpy.run_path(sys.argv[1])["UserDirsProbe"]()
cases = [
    ("home_crlf", b"XDG_DOWNLOAD_DIR=$HOME/Download\\\r\n", ("/benchhome/Download", "/benchhome/Documents")),
    ("home_eof", b"XDG_DOWNLOAD_DIR=$HOME/Download\\", ("/benchhome/Download\\", "/benchhome/Documents")),
    ("next_record_lf", b"XDG_DOWNLOAD_DIR=/first\\\nXDG_DOCUMENTS_DIR=/second\n", ("/first", "/second")),
    ("next_record_crlf", b"XDG_DOWNLOAD_DIR=/first\\\r\nXDG_DOCUMENTS_DIR=/second\r\n", ("/first", "/second")),
    ("other_variable_literal", b'XDG_DOWNLOAD_DIR="/data/$OTHER"\n', ("/data/$OTHER", "/benchhome/Documents")),
    ("unsupported_variable_ignored", b"XDG_DOWNLOAD_DIR=/valid\nXDG_DOWNLOAD_DIR=$OTHER/invalid\n", ("/valid", "/benchhome/Documents")),
    ("last_valid_assignment", b"XDG_DOWNLOAD_DIR=/old\nXDG_DOWNLOAD_DIR=/new\nXDG_DOWNLOAD_DIR=relative\n", ("/new", "/benchhome/Documents")),
    ("unterminated_quote_ignored", b'XDG_DOWNLOAD_DIR=/valid\nXDG_DOWNLOAD_DIR="$HOME/bad\\\n', ("/valid", "/benchhome/Documents")),
]
results = []
for name, content, expected in cases:
    actual = probe.load(content)
    results.append({"id": name, "content_hex": content.hex(), "expected": expected, "actual": actual, "passed": actual == expected})
print(json.dumps({"checks": results, "passed": all(r["passed"] for r in results)}, indent=2))
sys.exit(0 if all(r["passed"] for r in results) else 1)
