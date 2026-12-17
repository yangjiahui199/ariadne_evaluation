"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import Text, Whitespace, Punctuation, Name, Keyword, Error
from pygments.lexer import RegexLexer, default
from pygments.lexers.jvm import KotlinLexer


@pytest.fixture(scope='module')
def lexer():
    yield MyLexer()


class MyLexer(RegexLexer):
    """Test tuple state transitions including #pop."""
    tokens = {
        'root': [
            ('a', Text.Root, 'rag'),
            ('e', Text.Root),
            ('#', Text.Root, '#pop'),
            ('@', Text.Root, ('#pop', '#pop')),
            default(('beer', 'beer'))
        ],
        'beer': [
            ('d', Text.Beer, ('#pop', '#pop')),
        ],
        'rag': [
            ('b', Text.Rag, '#push'),
            ('c', Text.Rag, ('#pop', 'beer')),
        ],
    }


def test_tuple(lexer):
    toks = list(lexer.get_tokens_unprocessed('abcde'))
    assert toks == [
        (0, Text.Root, 'a'), (1, Text.Rag, 'b'), (2, Text.Rag, 'c'),
        (3, Text.Beer, 'd'), (4, Text.Root, 'e')]


def test_multiline(lexer):
    toks = list(lexer.get_tokens_unprocessed('a\ne'))
    assert toks == [
        (0, Text.Root, 'a'), (1, Whitespace, '\n'), (2, Text.Root, 'e')]


def test_default(lexer):
    toks = list(lexer.get_tokens_unprocessed('d'))
    assert toks == [(0, Text.Beer, 'd')]


def test_pop_empty_regular(lexer):
    toks = list(lexer.get_tokens_unprocessed('#e'))
    assert toks == [(0, Text.Root, '#'), (1, Text.Root, 'e')]


def test_pop_empty_tuple(lexer):
    toks = list(lexer.get_tokens_unprocessed('@e'))
    assert toks == [(0, Text.Root, '@'), (1, Text.Root, 'e')]


def test_kotlin_anonymous_companion_object_brace():
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens_unprocessed('companion object { val x = 1 }'))
    values = {val: tok for _, tok, val in toks}
    assert values['{'] is Punctuation
    assert values['val'] is Keyword.Declaration
    assert Error not in {tok for _, tok, _ in toks}


def test_kotlin_anonymous_object_expression_brace():
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens_unprocessed('object { val x = 1 }'))
    values = {val: tok for _, tok, val in toks}
    assert values['{'] is Punctuation
    assert values['val'] is Keyword.Declaration
    assert Error not in {tok for _, tok, _ in toks}


def test_kotlin_named_object_brace():
    lexer = KotlinLexer()
    for text in ('companion object Foo {', 'object Foo {', 'class Foo {'):
        toks = list(lexer.get_tokens_unprocessed(text))
        values = {val: tok for _, tok, val in toks}
        assert values['Foo'] is Name.Class
        assert values['{'] is Punctuation


def test_kotlin_next_class_after_anonymous_companion_not_polluted():
    lexer = KotlinLexer()
    text = ('class Foo {\n'
            '  companion object {\n'
            '    val x = 1\n'
            '  }\n'
            '}\n'
            '\n'
            'class Bar {\n'
            '  val y = 2\n'
            '}')
    toks = list(lexer.get_tokens_unprocessed(text))
    values = {val: tok for _, tok, val in toks}
    assert values['Bar'] is Name.Class
    assert Error not in {tok for _, tok, _ in toks}
    assert ''.join(val for _, _, val in toks) == text


def test_kotlin_next_class_after_anonymous_object_not_polluted():
    lexer = KotlinLexer()
    text = ('class Foo {\n'
            '  val obj = object {\n'
            '    val x = 1\n'
            '  }\n'
            '}\n'
            '\n'
            'class Bar {\n'
            '  val y = 2\n'
            '}')
    toks = list(lexer.get_tokens_unprocessed(text))
    values = {val: tok for _, tok, val in toks}
    assert values['Bar'] is Name.Class
    assert Error not in {tok for _, tok, _ in toks}
    assert ''.join(val for _, _, val in toks) == text


def test_kotlin_named_companion_object_brace():
    lexer = KotlinLexer()
    text = 'companion object Foo { val x = 1 }'
    toks = list(lexer.get_tokens_unprocessed(text))
    values = {val: tok for _, tok, val in toks}
    assert values['Foo'] is Name.Class
    assert values['{'] is Punctuation
    assert values['}'] is Punctuation
    assert values['val'] is Keyword.Declaration
    assert Error not in {tok for _, tok, _ in toks}


def test_kotlin_plain_class_brace():
    lexer = KotlinLexer()
    text = 'class Foo { val x = 1 }'
    toks = list(lexer.get_tokens_unprocessed(text))
    values = {val: tok for _, tok, val in toks}
    assert values['Foo'] is Name.Class
    assert values['{'] is Punctuation
    assert values['}'] is Punctuation
    assert Error not in {tok for _, tok, _ in toks}


def test_kotlin_nested_braces_remain_punctuation():
    lexer = KotlinLexer()
    text = 'class Foo { fun bar() { println("x") } }'
    toks = list(lexer.get_tokens_unprocessed(text))
    values = {val: tok for _, tok, val in toks}
    assert values['Foo'] is Name.Class
    assert values['bar'] is Name.Function
    assert Error not in {tok for _, tok, _ in toks}
    for _, tok, val in toks:
        if val in '{}()':
            assert tok is Punctuation
            assert tok is not Name.Class
