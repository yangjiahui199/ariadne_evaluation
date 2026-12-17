"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.lexers.jvm import KotlinLexer
from pygments.token import Keyword, Name, Number, Operator, Punctuation, Text, Whitespace
from pygments.lexer import RegexLexer, default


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


def test_kotlin_anonymous_companion_object():
    lexer = KotlinLexer()
    tokens = {v: t for _, t, v in lexer.get_tokens_unprocessed(
        'companion object { val x = 1 }')}
    # An anonymous ``companion object`` opens with a Punctuation brace, and the
    # lexer returns to root so the following members parse normally.
    assert tokens['{'] == Punctuation
    assert tokens['val'] == Keyword.Declaration
    assert tokens['x'] == Name.Variable


def test_kotlin_named_companion_object():
    lexer = KotlinLexer()
    tokens = {v: t for _, t, v in lexer.get_tokens_unprocessed(
        'companion object Foo { val x = 1 }')}
    # A named companion object still highlights its name as a class, and the
    # declaration body keeps its keywords, variables and closing brace.
    assert tokens['Foo'] == Name.Class
    assert tokens['{'] == Punctuation
    assert tokens['val'] == Keyword.Declaration
    assert tokens['x'] == Name.Variable
    assert tokens['}'] == Punctuation


def test_kotlin_class_name():
    lexer = KotlinLexer()
    tokens = {v: t for _, t, v in lexer.get_tokens_unprocessed(
        'class Foo { val x = 1 }')}
    # An ordinary class name still highlights as Name.Class.
    assert tokens['Foo'] == Name.Class
    assert tokens['{'] == Punctuation
    assert tokens['val'] == Keyword.Declaration
    assert tokens['x'] == Name.Variable
    assert tokens['}'] == Punctuation


def test_kotlin_nested_companion_object():
    lexer = KotlinLexer()
    toks = [(t, v) for _, t, v in lexer.get_tokens_unprocessed(
        'class Outer { companion object Foo { val x = 1 } }') if v.strip()]
    # A nested named companion inside a class keeps both names as Name.Class,
    # keywords as Keyword.Declaration, and every opening/closing brace as
    # Punctuation (no state-machine degradation).
    assert toks == [
        (Keyword.Declaration, 'class'),
        (Name.Class, 'Outer'),
        (Punctuation, '{'),
        (Keyword.Declaration, 'companion'),
        (Keyword.Declaration, 'object'),
        (Name.Class, 'Foo'),
        (Punctuation, '{'),
        (Keyword.Declaration, 'val'),
        (Name.Variable, 'x'),
        (Operator, '='),
        (Number, '1'),
        (Punctuation, '}'),
        (Punctuation, '}'),
    ]
