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


class _OldestEntryAlreadyRemoved(dict):
    """Simulate a concurrent eviction removing the oldest entry after the
    oldest key is read but before this parser deletes it."""

    def __iter__(self):
        keys = list(dict.keys(self))
        if keys:
            dict.__delitem__(self, keys[0])
        return iter(keys)


class _CacheChangedDuringIteration(dict):
    """Simulate the cache changing size after its iterator is created but
    before it is advanced, which makes next() raise RuntimeError."""

    def __iter__(self):
        iterator = dict.__iter__(self)
        self['concurrent-change'] = 'sentinel'
        return iterator


class _PurgedDuringEviction(dict):
    """Simulate a concurrent purge emptying the cache after the capacity
    check but before eviction reads the oldest key."""

    def __iter__(self):
        dict.clear(self)
        return iter([])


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
        # Rerun the test and half of these entries should be from the
        # cache but they should still be equal to compiled.
        for i in range(parser.Parser._MAX_SIZE + 1):
            compiled2.append(p.parse('foo%s' % i))
        self.assertEqual(len(compiled), len(compiled2))
        self.assertEqual(
            [expr.parsed for expr in compiled],
            [expr.parsed for expr in compiled2])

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

    def test_thread_safety_of_cache(self):
        errors = []
        expressions = [
            ''.join(random.choice(string.ascii_letters) for _ in range(3))
            for _ in range(2000)
        ]
        def worker():
            p = parser.Parser()
            for expression in expressions:
                try:
                    p.parse(expression)
                except Exception as e:
                    errors.append(e)

        threads = []
        for i in range(10):
            threads.append(threading.Thread(target=worker))
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])

    def test_cache_default_is_bounded_with_max_size_512(self):
        self.assertEqual(parser.Parser._MAX_SIZE, 512)
        self.assertIsInstance(parser.Parser._CACHE, dict)

    def test_cache_evicts_oldest_entry_when_full(self):
        saved_cache = parser.Parser._CACHE
        saved_max_size = parser.Parser._MAX_SIZE
        parser.Parser._CACHE = {}
        parser.Parser._MAX_SIZE = 2
        try:
            p = parser.Parser()
            p.parse('a')
            p.parse('b')
            self.assertEqual(list(parser.Parser._CACHE.keys()), ['a', 'b'])
            # The cache is full, so parsing a new expression evicts the
            # oldest inserted entry ('a') before inserting the new one.
            p.parse('c')
            self.assertEqual(list(parser.Parser._CACHE.keys()), ['b', 'c'])
        finally:
            parser.Parser._CACHE = saved_cache
            parser.Parser._MAX_SIZE = saved_max_size

    def test_cache_hit_does_not_reorder_entries(self):
        saved_cache = parser.Parser._CACHE
        saved_max_size = parser.Parser._MAX_SIZE
        parser.Parser._CACHE = {}
        parser.Parser._MAX_SIZE = 2
        try:
            p = parser.Parser()
            first = p.parse('a')
            p.parse('b')
            hit = p.parse('a')
            # A cache hit returns the exact same ParsedResult and must not
            # change the insertion order of the entries.
            self.assertIs(hit, first)
            self.assertEqual(list(parser.Parser._CACHE.keys()), ['a', 'b'])
        finally:
            parser.Parser._CACHE = saved_cache
            parser.Parser._MAX_SIZE = saved_max_size

    def test_free_cache_entries_tolerates_empty_cache(self):
        saved_cache = parser.Parser._CACHE
        parser.Parser._CACHE = {}
        try:
            # A concurrent purge can empty the cache between the capacity
            # check and the eviction; this must not raise and must signal
            # the caller to skip the write-back.
            self.assertFalse(parser.Parser()._free_cache_entries())
        finally:
            parser.Parser._CACHE = saved_cache

    def _assert_eviction_race_returns_result_without_writeback(
            self, cache, expression, data):
        # ``cache`` is installed as the class-level cache and simulates one
        # of the eviction races (oldest key already removed, cache changed
        # during iteration, or cache emptied).  parse() must return the same
        # result as a cold parse (both the parsed AST and search() behavior),
        # must not write the result back into the cache, and must not let the
        # race escape as an exception.
        saved_cache = parser.Parser._CACHE
        saved_max_size = parser.Parser._MAX_SIZE
        parser.Parser._CACHE = cache
        parser.Parser._MAX_SIZE = 1
        try:
            cold = parser.Parser()._do_parse(expression)
            result = parser.Parser().parse(expression)
            self.assertEqual(result.parsed, cold.parsed)
            self.assertEqual(result.search(data), cold.search(data))
            self.assertNotIn(expression, parser.Parser._CACHE)
        finally:
            parser.Parser._CACHE = saved_cache
            parser.Parser._MAX_SIZE = saved_max_size

    def test_eviction_race_oldest_key_already_removed(self):
        cache = _OldestEntryAlreadyRemoved()
        cache['a'] = parser.Parser()._do_parse('a')
        self._assert_eviction_race_returns_result_without_writeback(
            cache, 'foo.bar', {'foo': {'bar': 'baz'}})

    def test_eviction_race_cache_changed_during_iteration(self):
        cache = _CacheChangedDuringIteration()
        cache['a'] = parser.Parser()._do_parse('a')
        self._assert_eviction_race_returns_result_without_writeback(
            cache, 'foo.bar', {'foo': {'bar': 'baz'}})

    def test_eviction_race_cache_emptied(self):
        cache = _PurgedDuringEviction()
        cache['a'] = parser.Parser()._do_parse('a')
        self._assert_eviction_race_returns_result_without_writeback(
            cache, 'foo.bar', {'foo': {'bar': 'baz'}})

    def test_concurrent_eviction_does_not_change_results(self):
        saved_cache = parser.Parser._CACHE
        saved_max_size = parser.Parser._MAX_SIZE
        parser.Parser._CACHE = {}
        parser.Parser._MAX_SIZE = 4
        try:
            expressions = ['a', 'b', 'c', 'd', 'e', 'foo.bar', 'bar.baz',
                           'a.b.c']
            # Reference parse results computed before concurrent eviction.
            reference = {}
            for expression in expressions:
                reference[expression] = \
                    parser.Parser().parse(expression).parsed
            errors = []

            def worker():
                p = parser.Parser()
                for expression in expressions:
                    try:
                        result = p.parse(expression)
                        if result.parsed != reference[expression]:
                            errors.append(expression)
                    except Exception as e:
                        errors.append(e)

            threads = []
            for i in range(10):
                threads.append(threading.Thread(target=worker))
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

            self.assertEqual(errors, [])
        finally:
            parser.Parser._CACHE = saved_cache
            parser.Parser._MAX_SIZE = saved_max_size


class TestParserCachingContract(unittest.TestCase):
    """Regression tests for the four retained cache contracts (R11-R14).

    ``Parser._CACHE`` is shared by every test in the module, so each test
    snapshots and restores it (together with ``_MAX_SIZE``) to avoid leaking
    state into unrelated tests.
    """

    def setUp(self):
        self.parser = parser.Parser()
        self._saved_cache = parser.Parser._CACHE
        self._saved_max_size = parser.Parser._MAX_SIZE
        parser.Parser._CACHE = {}
        parser.Parser._MAX_SIZE = 512

    def tearDown(self):
        parser.Parser._CACHE = self._saved_cache
        parser.Parser._MAX_SIZE = self._saved_max_size

    # R11: Parser.purge() keeps its original contract.

    def test_purge_clears_cache_and_reparse_recaches(self):
        first = self.parser.parse('foo.bar')
        self.assertIn('foo.bar', parser.Parser._CACHE)

        parser.Parser.purge()
        self.assertEqual(len(parser.Parser._CACHE), 0)

        second = self.parser.parse('foo.bar')
        self.assertEqual(first.parsed, second.parsed)
        self.assertIsNot(first, second)
        self.assertIn('foo.bar', parser.Parser._CACHE)
        self.assertEqual(len(parser.Parser._CACHE), 1)

    def test_purge_keeps_max_size_and_returns_none(self):
        self.assertEqual(parser.Parser._MAX_SIZE, 512)
        self.parser.parse('foo')
        self.assertIsNone(parser.Parser.purge())
        self.assertEqual(parser.Parser._MAX_SIZE, 512)
        self.assertEqual(len(parser.Parser._CACHE), 0)

    # R12: cache hits reuse the exact same ParsedResult object.

    def test_cache_hit_reuses_same_object_and_search(self):
        first = self.parser.parse('foo.bar')
        hit = self.parser.parse('foo.bar')
        self.assertIs(hit, first)
        self.assertIsInstance(hit, parser.ParsedResult)
        data = {'foo': {'bar': 'baz'}}
        self.assertEqual(first.search(data), 'baz')
        self.assertEqual(hit.search(data), 'baz')

    # R13: valid expressions match a cold parse on hit/FIFO/race paths.

    def _assert_result_matches_cold_parse(self, expression, data):
        result = self.parser.parse(expression)
        cold = parser.Parser()._do_parse(expression)
        self.assertEqual(result.parsed, cold.parsed)
        self.assertEqual(result.search(data), cold.search(data))

    def test_hit_path_matches_cold_parse(self):
        cases = [
            ('foo', {'foo': 'bar'}),
            ('foo.bar', {'foo': {'bar': 'baz'}}),
            ('foo[0]', {'foo': ['a', 'b']}),
            ('foo[*].bar', {'foo': [{'bar': 'x'}, {'bar': 'y'}]}),
        ]
        # Populate the cache so the parse inside the helper is a hit.
        for expression, _ in cases:
            self.parser.parse(expression)
        for expression, data in cases:
            self._assert_result_matches_cold_parse(expression, data)

    def test_fifo_eviction_path_matches_cold_parse(self):
        parser.Parser._MAX_SIZE = 2
        cases = [
            ('a', {'a': 1}),
            ('b', {'b': 2}),
            ('c', {'c': 3}),
            ('d', {'d': 4}),
            ('foo.bar', {'foo': {'bar': 'baz'}}),
        ]
        for expression, data in cases:
            self._assert_result_matches_cold_parse(expression, data)

    def test_concurrent_race_path_matches_cold_parse(self):
        expression = 'foo.bar'
        data = {'foo': {'bar': 'baz'}}
        cold = parser.Parser()._do_parse(expression)
        seeded = parser.Parser()._do_parse('seed')
        caches = [
            _OldestEntryAlreadyRemoved(),
            _CacheChangedDuringIteration(),
            _PurgedDuringEviction(),
        ]
        for cache in caches:
            cache['seed'] = seeded
            parser.Parser._CACHE = cache
            parser.Parser._MAX_SIZE = 1
            try:
                result = parser.Parser().parse(expression)
            finally:
                parser.Parser._CACHE = self._saved_cache
                parser.Parser._MAX_SIZE = self._saved_max_size
            self.assertEqual(result.parsed, cold.parsed)
            self.assertEqual(result.search(data), cold.search(data))
            self.assertNotIn(expression, cache)

    # R14: invalid expressions raise the same exception and are never cached.

    def _assert_invalid_expression_raises_and_not_cached(
            self, expression, exception_type):
        with self.assertRaises(exception_type) as context:
            self.parser.parse(expression)
        self.assertIs(type(context.exception), exception_type)
        self.assertNotIn(expression, parser.Parser._CACHE)

    def test_invalid_expressions_raise_unchanged_and_not_cached(self):
        cases = [
            ('', exceptions.EmptyExpressionError),
            ('foo]baz', exceptions.ParseError),
            ('foo.{bar: baz,bar: bar', exceptions.IncompleteExpressionError),
            ('foo."bar', exceptions.LexerError),
        ]
        for expression, exception_type in cases:
            self._assert_invalid_expression_raises_and_not_cached(
                expression, exception_type)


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
