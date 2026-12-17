"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import Error, Keyword, Name, Punctuation, Text, Whitespace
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


def _has_subsequence(tokens, subsequence):
    """Return True if ``subsequence`` of ``(tokentype, value)`` tuples appears,
    in order, within ``tokens``."""
    it = iter(tokens)
    for item in subsequence:
        if item not in it:
            return False
    return True


def test_kotlin_companion_object_state():
    """Both anonymous and named companion objects tokenize correctly, and a
    later declaration in the same source file is not polluted."""
    lexer = KotlinLexer()
    text = (
        'class Anonymous {\n'
        '    companion object {\n'
        '        fun make() {}\n'
        '    }\n'
        '}\n'
        '\n'
        'class NamedHolder {\n'
        '    companion object Named {\n'
        '        fun create(): NamedHolder = NamedHolder()\n'
        '    }\n'
        '}\n'
        '\n'
        'class Next {\n'
        '    fun run() {}\n'
        '}\n'
    )

    tokens = list(lexer.get_tokens(text))

    # The whole input must be preserved, with no Error tokens.
    assert ''.join(value for _, value in tokens) == text
    assert Error not in [tok for tok, _ in tokens]

    emitted = {(tok, value) for tok, value in tokens}

    # Anonymous companion: ``companion object`` is directly followed by ``{``,
    # which is Punctuation and ends the "waiting for a class name" state.
    assert _has_subsequence(tokens, [
        (Keyword.Declaration, 'object'),
        (Text.Whitespace, ' '),
        (Punctuation, '{'),
    ])
    # The body identifier is a function name, not a class name.
    assert (Name.Function, 'make') in emitted
    assert (Name.Class, 'make') not in emitted

    # Named companion keeps its name as a class name.
    assert (Name.Class, 'Named') in emitted

    # Ordinary class declarations, before and after the companions, keep
    # Name.Class so a later declaration is not polluted.
    assert (Name.Class, 'Anonymous') in emitted
    assert (Name.Class, 'NamedHolder') in emitted
    assert (Name.Class, 'Next') in emitted
