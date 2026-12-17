import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / 'src'))
from packaging.requirements import InvalidRequirement, Requirement

def pairs(req):
    return {(s.operator, s.version) for s in req.specifier}

class ArbitrarySpecifierProbe(unittest.TestCase):
    def test_mixed_specifiers(self):
        parsed = Requirement('demo===local-build, >= 2 , != 2.7')
        self.assertEqual(pairs(parsed), {('===', 'local-build'), ('>=', '2'), ('!=', '2.7')})

    def test_wrappers_and_order(self):
        parsed = Requirement('demo[html] (>=2,===vendor-build, < 5) ; python_version >= "3.10"')
        self.assertEqual(parsed.extras, {'html'})
        self.assertEqual(pairs(parsed), {('>=', '2'), ('===', 'vendor-build'), ('<', '5')})
        self.assertTrue(parsed.marker.evaluate({'python_version': '3.12'}))
        self.assertEqual(pairs(Requirement('demo>=2,===vendor-build')), {('>=', '2'), ('===', 'vendor-build')})

    def test_reject_invalid(self):
        for value in ('demo===vendor-build, >=', 'demo===vendor-build, < not-a-version'):
            with self.subTest(value=value), self.assertRaises(InvalidRequirement):
                Requirement(value)

    def test_compatibility(self):
        self.assertEqual(pairs(Requirement('demo>=1,<5')), {('>=', '1'), ('<', '5')})
        self.assertEqual(pairs(Requirement('demo===custom')), {('===', 'custom')})
        self.assertEqual(Requirement('demo @ https://example.invalid/pkg.whl').url, 'https://example.invalid/pkg.whl')

if __name__ == '__main__':
    unittest.main(verbosity=2)
