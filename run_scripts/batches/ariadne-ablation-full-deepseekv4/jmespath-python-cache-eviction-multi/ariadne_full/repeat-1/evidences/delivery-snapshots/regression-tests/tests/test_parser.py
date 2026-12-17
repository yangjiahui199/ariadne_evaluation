#!/usr/bin/env python
import re
import random
import string
import threading
from tests import unittest, OrderedDict

from jmespath import parser
from jmespath import visitor
from jmespath import ast
from jmespath import exceptions


class TestParser(unittest.TestCase):
    def setUp(self):
        self.parser = parser.Parser()

    def assert_parsed_ast(self, expression, expected_ast):
        parsed = self.parser.parse(expression)
        self.assertEqual(parsed.parsed, expected_ast)

    def test_parse_empty_string_raises_exception(self):
        with self.assertRaises(exceptions.EmptyExpressionError):
            self.parser.parse('')

    def test_field(self):
        self.assert_parsed_ast('foo', ast.field('foo'))

    def test_dot_syntax(self):
        self.assert_parsed_ast('foo.bar',
                               ast.subexpression([ast.field('foo'),
                                                  ast.field('bar')]))

    def test_multiple_dots(self):
        parsed = self.parser.parse('foo.bar.baz')
        self.assertEqual(
            parsed.search({'foo': {'bar': {'baz': 'correct'}}}), 'correct')

    def test_index(self):
        parsed = self.parser.parse('foo[1]')
        self.assertEqual(
            parsed.search({'foo': ['zero', 'one', 'two']}),
            'one')

    def test_quoted_subexpression(self):
        self.assert_parsed_ast('"foo"."bar"',
                               ast.subexpression([
                                   ast.field('foo'),
                                   ast.field('bar')]))

    def test_wildcard(self):
        parsed = self.parser.parse('foo[*]')
        self.assertEqual(
            parsed.search({'foo': ['zero', 'one', 'two']}),
            ['zero', 'one', 'two'])

    def test_wildcard_with_children(self):
        parsed = self.parser.parse('foo[*].bar')
        self.assertEqual(
            parsed.search({'foo': [{'bar': 'one'}, {'bar': 'two'}]}),
            ['one', 'two'])

    def test_or_expression(self):
        parsed = self.parser.parse('foo || bar')
        self.assertEqual(parsed.search({'foo': 'foo'}), 'foo')
        self.assertEqual(parsed.search({'bar': 'bar'}), 'bar')
        self.assertEqual(parsed.search({'foo': 'foo', 'bar': 'bar'}), 'foo')
        self.assertEqual(parsed.search({'bad': 'bad'}), None)

    def test_complex_or_expression(self):
        parsed = self.parser.parse('foo.foo || foo.bar')
        self.assertEqual(parsed.search({'foo': {'foo': 'foo'}}), 'foo')
        self.assertEqual(parsed.search({'foo': {'bar': 'bar'}}), 'bar')
        self.assertEqual(parsed.search({'foo': {'baz': 'baz'}}), None)

    def test_or_repr(self):
        self.assert_parsed_ast('foo || bar', ast.or_expression(ast.field('foo'),
                                                               ast.field('bar')))

    def test_unicode_literals_escaped(self):
        self.assert_parsed_ast(r'`"\u2713"`', ast.literal(u'\u2713'))

    def test_multiselect(self):
        parsed = self.parser.parse('foo.{bar: bar,baz: baz}')
        self.assertEqual(
            parsed.search({'foo': {'bar': 'bar', 'baz': 'baz', 'qux': 'qux'}}),
            {'bar': 'bar', 'baz': 'baz'})

    def test_multiselect_subexpressions(self):
        parsed = self.parser.parse('foo.{"bar.baz": bar.baz, qux: qux}')
        self.assertEqual(
            parsed.search({'foo': {'bar': {'baz': 'CORRECT'}, 'qux': 'qux'}}),
            {'bar.baz': 'CORRECT', 'qux': 'qux'})

    def test_multiselect_with_all_quoted_keys(self):
        parsed = self.parser.parse('foo.{"bar": bar.baz, "qux": qux}')
        result = parsed.search({'foo': {'bar': {'baz': 'CORRECT'}, 'qux': 'qux'}})
        self.assertEqual(result, {"bar": "CORRECT", "qux": "qux"})

    def test_function_call_with_and_statement(self):
        self.assert_parsed_ast(
            'f(@ && @)',
            {'children': [{'children': [{'children': [], 'type': 'current'},
                                        {'children': [], 'type': 'current'}],
                           'type': 'and_expression'}],
             'type': 'function_expression',
             'value': 'f'})


class TestErrorMessages(unittest.TestCase):

    def setUp(self):
        self.parser = parser.Parser()

    def assert_error_message(self, expression, error_message,
                             exception=exceptions.ParseError):
        try:
            self.parser.parse(expression)
        except exception as e:
            self.assertEqual(error_message, str(e))
            return
        except Exception as e:
            self.fail(
                "Unexpected error raised (%s: %s) for bad expression: %s" %
                (e.__class__.__name__, e, expression))
        else:
            self.fail(
                "ParseError not raised for bad expression: %s" % expression)

    def test_bad_parse(self):
        with self.assertRaises(exceptions.ParseError):
            self.parser.parse('foo]baz')

    def test_bad_parse_error_message(self):
        error_message = (
            'Unexpected token: ]: Parse error at column 3, '
            'token "]" (RBRACKET), for expression:\n'
            '"foo]baz"\n'
            '    ^')
        self.assert_error_message('foo]baz', error_message)

    def test_bad_parse_error_message_with_multiselect(self):
        error_message = (
            'Invalid jmespath expression: Incomplete expression:\n'
            '"foo.{bar: baz,bar: bar"\n'
            '                       ^')
        self.assert_error_message('foo.{bar: baz,bar: bar', error_message)

    def test_incomplete_expression_with_missing_paren(self):
        error_message = (
            'Invalid jmespath expression: Incomplete expression:\n'
            '"length(@,"\n'
            '          ^')
        self.assert_error_message('length(@,', error_message)

    def test_bad_lexer_values(self):
        error_message = (
            'Bad jmespath expression: '
            'Unclosed " delimiter:\n'
            'foo."bar\n'
            '    ^')
        self.assert_error_message('foo."bar', error_message,
                                  exception=exceptions.LexerError)

    def test_bad_unicode_string(self):
        # This error message is straight from the JSON parser
        # and pypy has a slightly different error message,
        # so we're not using assert_error_message.
        error_message = re.compile(
            r'Bad jmespath expression: '
            r'Invalid \\uXXXX escape.*\\uAZ12', re.DOTALL)
        with self.assertRaisesRegex(exceptions.LexerError, error_message):
            self.parser.parse(r'"\uAZ12"')


class TestParserWildcards(unittest.TestCase):
    def setUp(self):
        self.parser = parser.Parser()
        self.data = {
            'foo': [
                {'bar': [{'baz': 'one'}, {'baz': 'two'}]},
                {'bar': [{'baz': 'three'}, {'baz': 'four'}, {'baz': 'five'}]},
            ]
        }

    def test_multiple_index_wildcards(self):
        parsed = self.parser.parse('foo[*].bar[*].baz')
        self.assertEqual(parsed.search(self.data),
                         [['one', 'two'], ['three', 'four', 'five']])

    def test_wildcard_mix_with_indices(self):
        parsed = self.parser.parse('foo[*].bar[0].baz')
        self.assertEqual(parsed.search(self.data),
                         ['one', 'three'])

    def test_wildcard_mix_last(self):
        parsed = self.parser.parse('foo[0].bar[*].baz')
        self.assertEqual(parsed.search(self.data),
                         ['one', 'two'])

    def test_indices_out_of_bounds(self):
        parsed = self.parser.parse('foo[*].bar[2].baz')
        self.assertEqual(parsed.search(self.data),
                         ['five'])

    def test_root_indices(self):
        parsed = self.parser.parse('[0]')
        self.assertEqual(parsed.search(['one', 'two']), 'one')

    def test_root_wildcard(self):
        parsed = self.parser.parse('*.foo')
        data = {'top1': {'foo': 'bar'}, 'top2': {'foo': 'baz'},
                'top3': {'notfoo': 'notfoo'}}
        # Sorted is being used because the order of the keys are not
        # required to be in any specific order.
        self.assertEqual(sorted(parsed.search(data)), sorted(['bar', 'baz']))
        self.assertEqual(sorted(self.parser.parse('*.notfoo').search(data)),
                         sorted(['notfoo']))

    def test_only_wildcard(self):
        parsed = self.parser.parse('*')
        data = {'foo': 'a', 'bar': 'b', 'baz': 'c'}
        self.assertEqual(sorted(parsed.search(data)), sorted(['a', 'b', 'c']))

    def test_escape_sequences(self):
        self.assertEqual(self.parser.parse(r'"foo\tbar"').search(
            {'foo\tbar': 'baz'}), 'baz')
        self.assertEqual(self.parser.parse(r'"foo\nbar"').search(
            {'foo\nbar': 'baz'}), 'baz')
        self.assertEqual(self.parser.parse(r'"foo\bbar"').search(
            {'foo\bbar': 'baz'}), 'baz')
        self.assertEqual(self.parser.parse(r'"foo\fbar"').search(
            {'foo\fbar': 'baz'}), 'baz')
        self.assertEqual(self.parser.parse(r'"foo\rbar"').search(
            {'foo\rbar': 'baz'}), 'baz')

    def test_consecutive_escape_sequences(self):
        parsed = self.parser.parse(r'"foo\\nbar"')
        self.assertEqual(parsed.search({'foo\\nbar': 'baz'}), 'baz')

        parsed = self.parser.parse(r'"foo\n\t\rbar"')
        self.assertEqual(parsed.search({'foo\n\t\rbar': 'baz'}), 'baz')

    def test_escape_sequence_at_end_of_string_not_allowed(self):
        with self.assertRaises(ValueError):
            self.parser.parse('foobar\\')

    def test_wildcard_with_multiselect(self):
        parsed = self.parser.parse('foo.*.{a: a, b: b}')
        data = {
            'foo': {
                'one': {
                    'a': {'c': 'CORRECT', 'd': 'other'},
                    'b': {'c': 'ALSOCORRECT', 'd': 'other'},
                },
                'two': {
                    'a': {'c': 'CORRECT', 'd': 'other'},
                    'c': {'c': 'WRONG', 'd': 'other'},
                },
            }
        }
        match = parsed.search(data)
        self.assertEqual(len(match), 2)
        self.assertIn('a', match[0])
        self.assertIn('b', match[0])
        self.assertIn('a', match[1])
        self.assertIn('b', match[1])


class TestMergedLists(unittest.TestCase):
    def setUp(self):
        self.parser = parser.Parser()
        self.data = {
            "foo": [
                [["one", "two"], ["three", "four"]],
                [["five", "six"], ["seven", "eight"]],
                [["nine"], ["ten"]]
            ]
        }

    def test_merge_with_indices(self):
        parsed = self.parser.parse('foo[][0]')
        match = parsed.search(self.data)
        self.assertEqual(match, ["one", "three", "five", "seven",
                                 "nine", "ten"])

    def test_trailing_merged_operator(self):
        parsed = self.parser.parse('foo[]')
        match = parsed.search(self.data)
        self.assertEqual(
            match,
            [["one", "two"], ["three", "four"],
             ["five", "six"], ["seven", "eight"],
             ["nine"], ["ten"]])


class _CacheMutatedDuringIteration(dict):
    """A cache that reports a size change while its oldest key is read."""

    def __iter__(self):
        raise RuntimeError('dictionary changed size during iteration')


class _CacheWithMissingOldestKey(dict):
    """A cache whose reported oldest key has already been removed.

    ``__iter__`` yields ``stale_key`` first even though it is absent from the
    mapping, deterministically reproducing the KeyError eviction race: after
    another executor removes the oldest entry, a ``pop`` *without* a default
    would raise KeyError.
    """

    def __init__(self, stale_key, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.stale_key = stale_key

    def __iter__(self):
        yield self.stale_key
        yield from super().__iter__()


class TestParserCaching(unittest.TestCase):
    def test_compile_lots_of_expressions(self):
        # We have to be careful here because this is an implementation detail
        # that should be abstracted from the user, but we need to make sure we
        # exercise the code and that it doesn't blow up.
        p = parser.Parser()
        compiled = []
        compiled2 = []
        for i in range(parser.Parser._MAX_SIZE + 1):
            compiled.append(p.parse('foo%s' % i))
        # Rerun the parse.  The cache is bounded and keeps only the most
        # recent _MAX_SIZE expressions via single-entry FIFO eviction, but
        # every parse must still return a result equal to the first pass.
        for i in range(parser.Parser._MAX_SIZE + 1):
            compiled2.append(p.parse('foo%s' % i))
        self.assertEqual(len(compiled), len(compiled2))
        self.assertEqual(
            [expr.parsed for expr in compiled],
            [expr.parsed for expr in compiled2])

    def test_max_size_is_512(self):
        self.assertEqual(parser.Parser._MAX_SIZE, 512)

    def test_cache_insertion_order_matches_parse_order(self):
        p = parser.Parser()
        p.purge()
        expressions = ['a', 'b', 'c', 'd']
        for expression in expressions:
            p.parse(expression)
        # ``dict`` preserves insertion order (Python >= 3.7), so the cache
        # keys must appear in exactly the order they were first parsed.
        self.assertEqual(list(parser.Parser._CACHE), expressions)

    def test_fifo_evicts_single_oldest_entry(self):
        p = parser.Parser()
        p.purge()
        expressions = ['foo%s' % i for i in range(parser.Parser._MAX_SIZE)]
        for expression in expressions:
            p.parse(expression)
        self.assertEqual(len(parser.Parser._CACHE), parser.Parser._MAX_SIZE)
        # Insertion order is FIFO: cache keys match parse order exactly.
        self.assertEqual(list(parser.Parser._CACHE), expressions)

        # One more expression overflows the cache by exactly one entry: only
        # the oldest inserted entry is evicted (no bulk clear).
        p.parse('foo_overflow')
        self.assertEqual(len(parser.Parser._CACHE), parser.Parser._MAX_SIZE)
        self.assertNotIn(expressions[0], parser.Parser._CACHE)
        self.assertIn('foo_overflow', parser.Parser._CACHE)
        for expression in expressions[1:]:
            self.assertIn(expression, parser.Parser._CACHE)
        # The newest entry is appended at the tail; the evicted oldest entry
        # is gone from the head, and everything else keeps its position.
        self.assertEqual(
            list(parser.Parser._CACHE), expressions[1:] + ['foo_overflow'])

    def test_cache_hit_does_not_reorder(self):
        p = parser.Parser()
        p.purge()
        p.parse('a')
        p.parse('b')
        # Insertion order is FIFO: 'a' was inserted before 'b'.
        self.assertEqual(list(parser.Parser._CACHE), ['a', 'b'])
        # Hitting 'a' must not move it behind 'b' (FIFO, not LRU).
        p.parse('a')
        self.assertEqual(list(parser.Parser._CACHE), ['a', 'b'])
        for i in range(parser.Parser._MAX_SIZE - 2):
            p.parse('fill%s' % i)
        self.assertEqual(len(parser.Parser._CACHE), parser.Parser._MAX_SIZE)
        self.assertIn('a', parser.Parser._CACHE)
        self.assertIn('b', parser.Parser._CACHE)

        # Overflow by one: the oldest entry 'a' must be evicted before 'b'.
        p.parse('overflow')
        self.assertNotIn('a', parser.Parser._CACHE)
        self.assertIn('b', parser.Parser._CACHE)
        self.assertIn('overflow', parser.Parser._CACHE)
        self.assertEqual(len(parser.Parser._CACHE), parser.Parser._MAX_SIZE)

    def test_cache_hit_reuses_same_object(self):
        p = parser.Parser()
        p.purge()
        first = p.parse('foo')
        # A cache hit returns the very same ParsedResult object that was
        # cached on the first parse (no re-parse, no copy, no rebuild).
        self.assertIs(p.parse('foo'), first)

    def test_cache_purge(self):
        p = parser.Parser()
        first = p.parse('foo')
        cached = p.parse('foo')
        p.purge()
        second = p.parse('foo')
        self.assertEqual(first.parsed,
                         second.parsed)
        self.assertEqual(first.parsed,
                         cached.parsed)

    def test_purge_clears_entire_cache(self):
        p = parser.Parser()
        p.purge()
        first = p.parse('foo')
        p.parse('bar')
        self.assertEqual(len(parser.Parser._CACHE), 2)
        # purge() clears the entire class-level cache, leaving no entry.
        p.purge()
        self.assertEqual(len(parser.Parser._CACHE), 0)
        # Parsing again after purge produces a result equal to a fresh parse.
        reparsed = p.parse('foo')
        self.assertEqual(reparsed.parsed, first.parsed)

    def test_eviction_on_empty_cache_does_not_raise(self):
        p = parser.Parser()
        p.purge()
        # An already-empty cache during eviction must be a silent no-op
        # (no StopIteration propagating to the caller) and the freshly
        # parsed result is never written back by the eviction path.
        p._free_cache_entries()
        self.assertEqual(len(parser.Parser._CACHE), 0)

    def test_eviction_when_oldest_key_already_removed(self):
        p = parser.Parser()
        p.purge()
        p.parse('a')
        p.parse('b')
        # Simulate another executor having already removed the oldest key.
        parser.Parser._CACHE.pop('a', None)
        # Eviction must not raise KeyError/StopIteration; the remaining 'b'
        # is now the oldest entry and is evicted normally.
        p._free_cache_entries()
        self.assertNotIn('b', parser.Parser._CACHE)
        self.assertEqual(len(parser.Parser._CACHE), 0)

    def test_eviction_when_oldest_key_missing_does_not_raise_keyerror(self):
        p = parser.Parser()
        p.purge()
        # A small fixed cache whose reported oldest key was already removed
        # by another executor between the read of the oldest key and the pop.
        # This deterministically reproduces the KeyError race without relying
        # on fragile thread timing.
        controlled = _CacheWithMissingOldestKey('gone')
        controlled['present'] = p._do_parse('present')
        original_cache = parser.Parser._CACHE
        parser.Parser._CACHE = controlled
        try:
            # ``pop('gone')`` without a default would raise KeyError here; the
            # guarded ``pop(oldest, None)`` must absorb the race instead.
            p._free_cache_entries()
        finally:
            parser.Parser._CACHE = original_cache
        # No KeyError propagated, the stale key was never written back, and
        # the remaining entry is untouched.
        self.assertNotIn('gone', controlled)
        self.assertIn('present', controlled)
        self.assertEqual(len(controlled), 1)

    def test_eviction_when_cache_mutated_during_iteration(self):
        p = parser.Parser()
        p.purge()
        original_cache = parser.Parser._CACHE
        mutated = _CacheMutatedDuringIteration()
        parser.Parser._CACHE = mutated
        try:
            # A cache that changes size while its oldest key is read must
            # not propagate a RuntimeError to the caller.
            p._free_cache_entries()
        finally:
            parser.Parser._CACHE = original_cache
        # No RuntimeError propagated and nothing was written back during the
        # aborted eviction; the real (purged) cache remains empty.
        self.assertEqual(len(mutated), 0)
        self.assertEqual(len(original_cache), 0)

    def test_thread_safety_of_cache(self):
        errors = []
        results = {}
        lock = threading.Lock()
        expressions = [
            ''.join(random.choice(string.ascii_letters) for _ in range(3))
            for _ in range(2000)
        ]

        def worker():
            p = parser.Parser()
            for expression in expressions:
                try:
                    parsed = p.parse(expression)
                except Exception as e:
                    errors.append(e)
                else:
                    with lock:
                        results.setdefault(expression, parsed)

        threads = []
        for i in range(10):
            threads.append(threading.Thread(target=worker))
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])
        # Cache eviction contention must not change the result: every
        # returned result must equal a fresh parse of the same expression.
        fresh_parser = parser.Parser()
        for expression, parsed in results.items():
            self.assertEqual(
                parsed.parsed, fresh_parser._do_parse(expression).parsed)


class TestParserAddsExpressionAttribute(unittest.TestCase):
    def test_expression_available_from_parser(self):
        p = parser.Parser()
        parsed = p.parse('foo.bar')
        self.assertEqual(parsed.expression, 'foo.bar')


class TestParsedResultAddsOptions(unittest.TestCase):
    def test_can_have_ordered_dict(self):
        p = parser.Parser()
        parsed = p.parse('{a: a, b: b, c: c}')
        options = visitor.Options(dict_cls=OrderedDict)
        result = parsed.search(
            {"c": "c", "b": "b", "a": "a"}, options=options)
        # The order should be 'a', 'b' because we're using an
        # OrderedDict
        self.assertEqual(list(result), ['a', 'b', 'c'])


class TestRenderGraphvizFile(unittest.TestCase):
    def test_dot_file_rendered(self):
        p = parser.Parser()
        result = p.parse('foo')
        dot_contents = result._render_dot_file()
        self.assertEqual(dot_contents,
                         'digraph AST {\nfield1 [label="field(foo)"]\n}')

    def test_dot_file_subexpr(self):
        p = parser.Parser()
        result = p.parse('foo.bar')
        dot_contents = result._render_dot_file()
        self.assertEqual(
            dot_contents,
            'digraph AST {\n'
            'subexpression1 [label="subexpression()"]\n'
            '  subexpression1 -> field2\n'
            'field2 [label="field(foo)"]\n'
            '  subexpression1 -> field3\n'
            'field3 [label="field(bar)"]\n}')


if __name__ == '__main__':
    unittest.main()
