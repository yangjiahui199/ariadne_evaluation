"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import Text, Whitespace, Keyword, Name, Punctuation, Error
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


def test_kotlin_anonymous_companion_object():
    """An anonymous companion object (``companion object { fun make() {} }``)
    has no name: the opening brace is punctuation and ends the class-name
    state, so the body is not read as a class name."""
    src = 'companion object { fun make() {} }'
    toks = list(KotlinLexer().get_tokens_unprocessed(src))
    assert [(tok, val) for _, tok, val in toks] == [
        (Keyword.Declaration, 'companion'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'object'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'fun'),
        (Whitespace, ' '),
        (Name.Function, 'make'),
        (Punctuation, '('),
        (Punctuation, ')'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Punctuation, '}'),
        (Whitespace, ' '),
        (Punctuation, '}'),
    ]
    # The body is never read as a class name and no token is an Error.
    assert not any(tok is Name.Class for _, tok, _ in toks)
    assert not any(tok is Error for _, tok, _ in toks)
    # Every character of the source is preserved.
    assert ''.join(val for _, _, val in toks) == src


def test_kotlin_anonymous_companion_then_class():
    """A class declaration following a class containing an anonymous
    companion object must not inherit the abandoned class-name state: its name
    is a Name.Class and no source text or token is lost."""
    src = (
        'class Outer {\n'
        '    companion object {\n'
        '        fun bar() {}\n'
        '    }\n'
        '}\n'
        'class Next(val x: Int)\n'
    )
    toks = list(KotlinLexer().get_tokens_unprocessed(src))
    # The following declaration's name is a class, not a stray identifier.
    assert (Name.Class, 'Next') in [(tok, val) for _, tok, val in toks]
    # No token is mis-emitted as an Error.
    assert not any(tok is Error for _, tok, val in toks)
    # Every character of the source is preserved.
    assert ''.join(val for _, _, val in toks) == src


def test_kotlin_named_companion_object():
    """A named companion (``companion object Foo {``) keeps its name a
    Name.Class just like an ordinary class, and the surrounding braces remain
    punctuation with no stray Error tokens."""
    src = (
        'class Bar {\n'
        '    companion object Foo {\n'
        '        fun baz() {}\n'
        '    }\n'
        '}\n'
        'class Qux\n'
    )
    toks = list(KotlinLexer().get_tokens_unprocessed(src))
    pairs = [(tok, val) for _, tok, val in toks]
    # The companion name and the class names are all classes.
    for name in ('Bar', 'Foo', 'Qux'):
        assert (Name.Class, name) in pairs
    # Braces stay punctuation.
    assert all(tok is Punctuation for tok, val in pairs if val in '{}')
    # No stray Error tokens and no source text is lost.
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == src
