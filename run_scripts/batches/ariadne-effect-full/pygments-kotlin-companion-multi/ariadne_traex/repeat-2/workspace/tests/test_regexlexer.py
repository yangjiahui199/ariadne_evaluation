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


def test_kotlin_anonymous_companion_object_brace():
    # The opening brace of an anonymous companion object must be a
    # Punctuation and must pop the object-header state, so that the tokens
    # after ``{`` are lexed in root rather than as a class name.
    lexer = KotlinLexer()
    toks = [(t, v) for _, t, v in lexer.get_tokens_unprocessed(
        'companion object { val x = 1 }')]

    assert not any(t is Error for t, _ in toks)
    by_value = {v: t for t, v in toks}
    assert by_value['{'] is Punctuation
    assert by_value['val'] is Keyword.Declaration
    assert by_value['x'] is Name.Variable


def test_kotlin_anonymous_object_brace():
    # Same object-header mechanism for a bare anonymous ``object { ... }``.
    lexer = KotlinLexer()
    toks = [(t, v) for _, t, v in lexer.get_tokens_unprocessed(
        'object { val y = 2 }')]

    assert not any(t is Error for t, _ in toks)
    by_value = {v: t for t, v in toks}
    assert by_value['{'] is Punctuation
    assert by_value['val'] is Keyword.Declaration
    assert by_value['y'] is Name.Variable


def test_kotlin_anonymous_companion_then_next_class():
    # An anonymous ``companion object { ... }`` ends the enclosing class and
    # must not leave the object-header state waiting for a class name, so the
    # next declaration's name is still a Name.Class and no text is lost.
    lexer = KotlinLexer()
    source = ('class Outer { companion object { val x = 1 } } '
              'class Next { val y = 2 }')
    toks = [(t, v) for _, t, v in lexer.get_tokens_unprocessed(source)]

    assert not any(t is Error for t, _ in toks)
    by_value = {v: t for t, v in toks}
    assert by_value['Outer'] is Name.Class
    assert by_value['Next'] is Name.Class
    assert by_value['{'] is Punctuation
    assert by_value['}'] is Punctuation
    assert by_value['val'] is Keyword.Declaration
    assert by_value['x'] is Name.Variable
    assert by_value['y'] is Name.Variable
    assert ''.join(v for _, v in toks) == source


def test_kotlin_named_companion_name():
    # A named companion object keeps its name as a Name.Class and its
    # surrounding braces as Punctuation; the source is fully consumed.
    lexer = KotlinLexer()
    source = 'companion object Name { val x = 1 }'
    toks = [(t, v) for _, t, v in lexer.get_tokens_unprocessed(source)]

    assert not any(t is Error for t, _ in toks)
    by_value = {v: t for t, v in toks}
    assert by_value['Name'] is Name.Class
    assert by_value['{'] is Punctuation
    assert by_value['}'] is Punctuation
    assert by_value['val'] is Keyword.Declaration
    assert by_value['x'] is Name.Variable
    assert ''.join(v for _, v in toks) == source


def test_kotlin_class_name():
    # A plain Kotlin class keeps its name as a Name.Class and its braces as
    # Punctuation; the source is fully consumed.
    lexer = KotlinLexer()
    source = 'class Foo { val y = 2 }'
    toks = [(t, v) for _, t, v in lexer.get_tokens_unprocessed(source)]

    assert not any(t is Error for t, _ in toks)
    by_value = {v: t for t, v in toks}
    assert by_value['Foo'] is Name.Class
    assert by_value['{'] is Punctuation
    assert by_value['}'] is Punctuation
    assert by_value['val'] is Keyword.Declaration
    assert by_value['y'] is Name.Variable
    assert ''.join(v for _, v in toks) == source


def test_kotlin_anonymous_companion_fun_make():
    # The body of an anonymous companion object is lexed in root after its
    # opening brace, so ``fun make() {}`` yields no class name at all: ``{``
    # is Punctuation, ``fun`` a declaration keyword and ``make`` a function
    # name, with the whole source consumed and no Error token.
    lexer = KotlinLexer()
    source = 'companion object { fun make() {} }'
    toks = [(t, v) for _, t, v in lexer.get_tokens_unprocessed(source)]

    assert not any(t is Error for t, _ in toks)
    assert not any(t is Name.Class for t, _ in toks)
    by_value = {v: t for t, v in toks}
    assert by_value['{'] is Punctuation
    assert by_value['fun'] is Keyword.Declaration
    assert by_value['make'] is Name.Function
    assert ''.join(v for _, v in toks) == source
