"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.lexers.jvm import KotlinLexer
from pygments.token import Error, Keyword, Name, Number, Operator, Punctuation, Text, Whitespace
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


def test_kotlin_declarations_after_anonymous_companion_object():
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens_unprocessed(
        'companion object { val x = 1 }\nclass Country(val name: String)'))
    tokens = {v: t for _, t, v in toks}
    # Once the anonymous companion object closes, the lexer is back in root, so
    # the following top-level class declaration parses normally instead of being
    # swallowed by the class-name state.
    assert tokens['class'] == Keyword.Declaration
    assert tokens['Country'] == Name.Class
    assert tokens['val'] == Keyword.Declaration
    assert tokens['name'] == Name.Variable
    assert not any(t is Error for _, t, _ in toks)


def test_kotlin_declarations_after_named_companion_object():
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens_unprocessed(
        'class Widget { companion object Foo { val x = 1 } }\n'
        'class Country(val name: String)'))
    tokens = {v: t for _, t, v in toks}
    # A nested named companion keeps every class name as Name.Class, and the
    # following top-level class declaration still parses with no Error tokens.
    assert tokens['Widget'] == Name.Class
    assert tokens['Foo'] == Name.Class
    assert tokens['Country'] == Name.Class
    assert tokens['class'] == Keyword.Declaration
    assert tokens['val'] == Keyword.Declaration
    assert tokens['{'] == Punctuation
    assert tokens['}'] == Punctuation
    assert not any(t is Error for _, t, _ in toks)
