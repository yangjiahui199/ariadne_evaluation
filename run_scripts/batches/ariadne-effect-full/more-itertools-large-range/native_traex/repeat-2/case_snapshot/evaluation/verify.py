import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from more_itertools import numeric_range

N = 2**100

class NumericRangeProbe(unittest.TestCase):
    def test_large_equality(self):
        for a, b in [((3, N, 4), (3, N + 2, 4)), ((N, 3, -4), (N, 2, -4))]:
            self.assertEqual(range(*a), range(*b))
            self.assertEqual(numeric_range(*a), numeric_range(*b))

    def test_large_inequality(self):
        for b in [(2, N, 1), (1, N, 2), (1, N + 1, 1)]:
            self.assertNotEqual(numeric_range(1, N), numeric_range(*b))

    def test_large_hash(self):
        for args in [(3, N, 4), (N, 12, -4)]:
            value = numeric_range(*args)
            self.assertEqual(hash(value), hash(range(*args)))
            self.assertEqual({value: 9}[numeric_range(*args)], 9)

    def test_len_and_small_compat(self):
        with self.assertRaises(OverflowError):
            len(numeric_range(N))
        self.assertEqual(list(numeric_range(2, 7, 2)), [2, 4, 6])
        self.assertEqual(numeric_range(1, 0), numeric_range(8, 8))
        self.assertEqual(numeric_range(2, 3), numeric_range(2, 4, 9))

if __name__ == '__main__':
    unittest.main(verbosity=2)
