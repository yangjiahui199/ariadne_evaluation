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

    def test_max_size_is_512(self):
        self.assertEqual(parser.Parser._MAX_SIZE, 512)

    def test_fifo_eviction_evicts_oldest_entry(self):
        p = parser.Parser()
        original_cache = parser.Parser._CACHE
        parser.Parser._CACHE = {}
        try:
            for i in range(parser.Parser._MAX_SIZE + 1):
                p.parse('foo%s' % i)
            cache = parser.Parser._CACHE
            # The cache stays bounded by the configured maximum.
            self.assertEqual(len(cache), parser.Parser._MAX_SIZE)
            # The earliest inserted entry is evicted first.
            self.assertNotIn('foo0', cache)
            self.assertIn('foo1', cache)
            # The newest expression is cached after the eviction.
            self.assertIn('foo%s' % parser.Parser._MAX_SIZE, cache)
        finally:
            parser.Parser._CACHE = original_cache

    def test_cache_hit_does_not_reorder_entries(self):
        p = parser.Parser()
        original_cache = parser.Parser._CACHE
        parser.Parser._CACHE = {}
        try:
            p.parse('a')
            p.parse('b')
            p.parse('c')
            before = list(parser.Parser._CACHE.keys())
            # Hits must return the cached result without reordering entries.
            p.parse('a')
            p.parse('b')
            p.parse('c')
            self.assertEqual(before, list(parser.Parser._CACHE.keys()))
            # A new entry is appended to the end without reordering.
            p.parse('d')
            self.assertEqual(list(parser.Parser._CACHE.keys()),
                             ['a', 'b', 'c', 'd'])
        finally:
            parser.Parser._CACHE = original_cache

    def test_eviction_removes_single_entry_without_bulk_clear(self):
        p = parser.Parser()
        original_cache = parser.Parser._CACHE
        parser.Parser._CACHE = {}
        try:
            for i in range(parser.Parser._MAX_SIZE):
                p.parse('foo%s' % i)
            self.assertEqual(len(parser.Parser._CACHE), parser.Parser._MAX_SIZE)
            # Overflowing by several entries evicts exactly one entry per
            # insert rather than bulk-clearing the cache.
            for i in range(3):
                p.parse('overflow%s' % i)
            self.assertEqual(len(parser.Parser._CACHE), parser.Parser._MAX_SIZE)
            # The three oldest entries were each evicted individually, while
            # the rest of the cache survived.
            self.assertNotIn('foo0', parser.Parser._CACHE)
            self.assertNotIn('foo1', parser.Parser._CACHE)
            self.assertNotIn('foo2', parser.Parser._CACHE)
            self.assertIn('foo3', parser.Parser._CACHE)
            self.assertIn('overflow2', parser.Parser._CACHE)
        finally:
            parser.Parser._CACHE = original_cache

    def test_free_cache_entries_ignores_evicted_oldest_key(self):
        # Simulate the race where the oldest cache entry has already been
        # removed by another executor between the time _free_cache_entries
        # reads the key and the time it removes it.  Eviction must not raise
        # and must not affect the result of parsing.
        p = parser.Parser()

        class StaleCache(dict):
            def __iter__(self):
                yield 'already-evicted'
                for key in dict.__iter__(self):
                    yield key

        stale_cache = StaleCache(foo='parsed-foo')
        original_cache = parser.Parser._CACHE
        parser.Parser._CACHE = stale_cache
        try:
            # Should not raise KeyError even though the oldest key no
            # longer exists.
            p._free_cache_entries()
        finally:
            parser.Parser._CACHE = original_cache
        self.assertEqual(stale_cache['foo'], 'parsed-foo')
        self.assertNotIn('already-evicted', stale_cache)

    def test_race_evict_key_already_deleted_returns_result_without_write(self):
        # Deterministically reproduce the race where the oldest key has
        # already been removed by another executor by the time eviction tries
        # to remove it.  A small fixed capacity (1) triggers eviction and a
        # dict subclass whose __iter__ first yields an already-deleted key
        # constructs the race without relying on thread timing.  parse() must
        # still return the parsed result, must not write it back to the
        # cache, and must not propagate the race to the caller.
        p = parser.Parser()

        class AlreadyDeletedCache(dict):
            def __iter__(self):
                yield 'already-evicted'
                for key in dict.__iter__(self):
                    yield key

        race_cache = AlreadyDeletedCache(oldest='parsed-oldest')
        original_cache = parser.Parser._CACHE
        original_max_size = parser.Parser._MAX_SIZE
        parser.Parser._CACHE = race_cache
        parser.Parser._MAX_SIZE = 1
        try:
            result = p.parse('race_key_deleted')
        finally:
            parser.Parser._CACHE = original_cache
            parser.Parser._MAX_SIZE = original_max_size
        self.assertEqual(result.parsed, ast.field('race_key_deleted'))
        self.assertNotIn('race_key_deleted', race_cache)

    def test_race_cache_mutated_during_iteration_returns_result_without_write(self):
        # Deterministically reproduce the race where the cache is mutated
        # while eviction is iterating to find the oldest key (RuntimeError).
        # A small fixed capacity (1) triggers eviction and a dict subclass
        # whose __iter__ raises RuntimeError constructs the race without
        # relying on thread timing.  parse() must still return the parsed
        # result, must not write it back, and must not propagate the race to
        # the caller.
        p = parser.Parser()

        class MutatedCache(dict):
            def __iter__(self):
                raise RuntimeError('dictionary changed size during iteration')

        race_cache = MutatedCache(oldest='parsed-oldest')
        original_cache = parser.Parser._CACHE
        original_max_size = parser.Parser._MAX_SIZE
        parser.Parser._CACHE = race_cache
        parser.Parser._MAX_SIZE = 1
        try:
            result = p.parse('race_mutated_during_iteration')
        finally:
            parser.Parser._CACHE = original_cache
            parser.Parser._MAX_SIZE = original_max_size
        self.assertEqual(result.parsed,
                         ast.field('race_mutated_during_iteration'))
        self.assertNotIn('race_mutated_during_iteration', race_cache)

    def test_race_cache_empty_returns_result_without_write(self):
        # Deterministically reproduce the race where the cache is emptied
        # after the size check but before eviction reads the oldest key
        # (StopIteration).  A small fixed capacity (1) triggers eviction and
        # a dict subclass whose __iter__ is empty constructs the race without
        # relying on thread timing.  parse() must still return the parsed
        # result, must not write it back, and must not propagate the race to
        # the caller.
        p = parser.Parser()

        class EmptiedCache(dict):
            def __iter__(self):
                return iter(())

        race_cache = EmptiedCache(oldest='parsed-oldest')
        original_cache = parser.Parser._CACHE
        original_max_size = parser.Parser._MAX_SIZE
        parser.Parser._CACHE = race_cache
        parser.Parser._MAX_SIZE = 1
        try:
            result = p.parse('race_cache_empty')
        finally:
            parser.Parser._CACHE = original_cache
            parser.Parser._MAX_SIZE = original_max_size
        self.assertEqual(result.parsed, ast.field('race_cache_empty'))
        self.assertNotIn('race_cache_empty', race_cache)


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
