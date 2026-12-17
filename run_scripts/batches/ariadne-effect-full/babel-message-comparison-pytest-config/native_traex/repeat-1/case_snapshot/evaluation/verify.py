import operator
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from babel.messages.catalog import Message


class ComparisonProbe(unittest.TestCase):
    def test_foreign_dunders(self):
        message = Message('label')
        for name in ('__eq__', '__ne__', '__lt__', '__le__', '__gt__', '__ge__'):
            for value in (None, 'label', object()):
                with self.subTest(name=name, value=value):
                    self.assertIs(getattr(message, name)(value), NotImplemented)

    def test_equality(self):
        message = Message('manifest')
        for value in (None, object(), 'manifest'):
            self.assertFalse(message == value)
            self.assertFalse(value == message)
            self.assertTrue(message != value)
            self.assertTrue(value != message)

    def test_ordering_reflection(self):
        message = Message('entry')
        for compare in (operator.lt, operator.le, operator.gt, operator.ge):
            with self.subTest(compare=compare), self.assertRaises(TypeError):
                compare(message, object())
        class ProvidesReverse:
            def __gt__(self, other):
                return isinstance(other, Message)
            def __eq__(self, other):
                return isinstance(other, Message)
        self.assertTrue(message < ProvidesReverse())
        self.assertTrue(message == ProvidesReverse())

    def test_legacy_message(self):
        class Derived(Message):
            pass
        self.assertEqual(Message(('leaf', 'leaves'), context='x'), Derived('leaf', context='x'))
        self.assertLess(Message('leaf', context='a'), Message('leaf', context='z'))
        self.assertLess(Message('alpha'), Message('zulu'))
        self.assertNotEqual(Message('key', context='a'), Message('key', context='b'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
