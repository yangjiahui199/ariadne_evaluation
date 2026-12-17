import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from more_itertools import numeric_range


class LargeRangeSupplement(unittest.TestCase):
    def test_inequality_both_directions(self):
        n = 2**100
        for a, variants in [
            ((1, n, 1), [(2, n + 1, 1), (1, n + 1, 1), (1, n, 2)]),
            ((n, 1, -1), [(n - 1, 0, -1), (n, 0, -1), (n, 1, -2)]),
        ]:
            for b in variants:
                with self.subTest(a=a, b=b):
                    x, y = numeric_range(*a), numeric_range(*b)
                    self.assertEqual(x == y, range(*a) == range(*b))
                    self.assertEqual(x != y, range(*a) != range(*b))
                    self.assertNotEqual(x, y)

    def test_equivalent_stops_dictionary_keys(self):
        n = 2**100
        for a, b in [((3, n, 4), (3, n + 2, 4)), ((n, 3, -4), (n, 2, -4))]:
            with self.subTest(a=a, b=b):
                x, y = numeric_range(*a), numeric_range(*b)
                self.assertEqual(x, y)
                self.assertEqual(hash(x), hash(y))
                self.assertEqual(hash(x), hash(range(*a)))
                self.assertEqual({x: 'same-key'}[y], 'same-key')


if __name__ == '__main__':
    unittest.main(verbosity=2)
