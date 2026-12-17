import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from boltons.fileutils import rotate_file

class RotationProbe(unittest.TestCase):
    def rotation(self, name, keep, generations):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            active = root / name
            for i in range(generations):
                active.write_text(str(i))
                rotate_file(active, keep=keep)
            self.assertFalse(active.exists())
            return {p.name: p.read_text() for p in root.iterdir()}

    def test_retention_full(self):
        self.assertEqual(self.rotation('audit.log', 3, 6), {'audit.1.log':'5', 'audit.2.log':'4', 'audit.3.log':'3'})

    def test_keep_one(self):
        self.assertEqual(self.rotation('event.log', 1, 4), {'event.1.log':'3'})

    def test_no_extension(self):
        self.assertEqual(self.rotation('journal', 2, 4), {'journal.1':'3', 'journal.2':'2'})

    def test_existing_edges(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            active = root / 'data.log'
            active.write_text('new')
            (root/'data.2.log').write_text('old')
            rotate_file(active, keep=4)
            self.assertEqual({p.name:p.read_text() for p in root.iterdir()}, {'data.1.log':'new', 'data.3.log':'old'})
            active.write_text('unchanged')
            with self.assertRaises(ValueError):
                rotate_file(active, keep=0)
            self.assertEqual(active.read_text(), 'unchanged')
            self.assertEqual((root/'data.3.log').read_text(), 'old')

if __name__ == '__main__':
    unittest.main(verbosity=2)
