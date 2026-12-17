import ast
import inspect
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from more_itertools import split_into


class SplitIntoStrictProbe(unittest.TestCase):
    def test_signature_and_legacy(self):
        strict = inspect.signature(split_into).parameters["strict"]
        self.assertEqual(strict.kind, inspect.Parameter.KEYWORD_ONLY)
        self.assertIs(strict.default, False)
        expected = [[1, 2], [3], []]
        self.assertEqual(list(split_into([1, 2, 3], [2, 4, 1])), expected)
        self.assertEqual(list(split_into([1, 2, 3], [2, 4, 1], strict=False)), expected)

    def test_short_chunk(self):
        items = split_into(iter(range(4)), [2, 3, 1], strict=True)
        self.assertEqual(next(items), [0, 1])
        with self.assertRaises(ValueError):
            next(items)
        with self.assertRaises(ValueError):
            next(split_into([], [1], strict=True))

    def test_zero_none_and_extra(self):
        self.assertEqual(list(split_into([], [0, 0], strict=True)), [[], []])
        self.assertEqual(list(split_into(range(4), [0, 1, None, 99], strict=True)), [[], [0], [1, 2, 3]])
        self.assertEqual(list(split_into(range(4), [2], strict=True)), [[0, 1]])
        self.assertEqual(list(split_into(range(4), [], strict=True)), [])

    def test_lazy(self):
        pulled = []

        def records():
            for i in range(8):
                pulled.append(i)
                yield i

        def sizes():
            yield 0
            yield 2
            raise AssertionError("sizes was consumed too early")

        stream = split_into(records(), sizes(), strict=True)
        self.assertEqual(pulled, [])
        self.assertEqual(next(stream), [])
        self.assertEqual(pulled, [])
        self.assertEqual(next(stream), [0, 1])
        self.assertEqual(pulled, [0, 1])
        records_only = records()
        self.assertEqual(list(split_into(records_only, [1], strict=True)), [[0]])
        self.assertEqual(next(records_only), 1)

    def test_docs_and_type_declaration(self):
        self.assertIn("strict", inspect.getdoc(split_into) or "")
        self.assertIn("ValueError", inspect.getdoc(split_into) or "")
        definitions = [node for node in ast.parse(Path("more_itertools/more.pyi").read_text()).body
                       if isinstance(node, ast.FunctionDef) and node.name == "split_into"]
        self.assertTrue(definitions)
        for definition in definitions:
            flags = dict(zip((p.arg for p in definition.args.kwonlyargs), definition.args.kw_defaults))
            self.assertIn("strict", flags)
            strict = next(p for p in definition.args.kwonlyargs if p.arg == "strict")
            self.assertEqual(ast.unparse(strict.annotation), "bool")
            self.assertIsNotNone(flags["strict"], "strict should be optional in the stub")


if __name__ == "__main__":
    unittest.main(verbosity=2)
