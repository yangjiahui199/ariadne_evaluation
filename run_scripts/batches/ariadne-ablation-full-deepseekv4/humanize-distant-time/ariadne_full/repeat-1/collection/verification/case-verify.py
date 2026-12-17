import datetime as dt
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

source = Path.cwd() / 'src'
sys.path.insert(0, str(source))
if not (source / 'humanize' / '_version.py').is_file():
    version = types.ModuleType('humanize._version')
    version.__version__ = '0.0.0'
    sys.modules[version.__name__] = version
from humanize import naturaltime, precisedelta

class DistantTimeProbe(unittest.TestCase):
    def test_future_datetime(self):
        self.assertTrue(naturaltime(dt.datetime(9999, 6, 30), when=dt.datetime(2024, 1, 1)).endswith(' years from now'))

    def test_natural_delta_sign(self):
        value = dt.timedelta(days=850_000)
        with patch('humanize.time._now', return_value=dt.datetime(2000, 1, 1)):
            future = naturaltime(-value)
        past = naturaltime(value, when=dt.datetime(4500, 1, 1))
        self.assertTrue(future.endswith(' from now'))
        self.assertTrue(past.endswith(' ago'))
        self.assertEqual(future.removesuffix(' from now'), past.removesuffix(' ago'))

    def test_precise_delta(self):
        value = dt.timedelta(days=820_001, seconds=17)
        with patch('humanize.time._now', return_value=dt.datetime(2000, 1, 1)):
            future = precisedelta(-value)
        with patch('humanize.time._now', return_value=dt.datetime(4500, 1, 1)):
            past = precisedelta(value)
        self.assertEqual(future, past)
        self.assertIn('years', past)

    def test_nearby_compat(self):
        self.assertEqual(naturaltime(dt.timedelta(0)), 'now')
        self.assertEqual(naturaltime(dt.timedelta(seconds=12)), '12 seconds ago')
        self.assertEqual(naturaltime(dt.timedelta(seconds=-12)), '12 seconds from now')
        self.assertEqual(precisedelta(dt.timedelta(seconds=-12)), '12 seconds')

if __name__ == '__main__':
    unittest.main(verbosity=2)
