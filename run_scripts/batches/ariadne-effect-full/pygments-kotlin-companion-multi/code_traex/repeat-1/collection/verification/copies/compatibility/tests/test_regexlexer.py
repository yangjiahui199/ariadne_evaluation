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


def test_kotlin_anonymous_companion_object():
    lexer = KotlinLexer()
    code = 'companion object { fun foo() = 42 }'
    tokens = list(lexer.get_tokens_unprocessed(code))
    pairs = [(tok, val) for _, tok, val in tokens]
    # The '{' after an anonymous object header ends the class-name state and
    # must be a Punctuation, not an Error. The body then tokenizes in the
    # root state, so ``fun`` is a declaration and ``foo`` a function name
    # instead of both being misread as class names.
    assert not any(tok is Error for tok, _ in pairs)
    assert (Punctuation, '{') in pairs
    assert (Keyword.Declaration, 'fun') in pairs
    assert (Name.Function, 'foo') in pairs


def test_kotlin_anonymous_companion_object_followed_by_class():
    lexer = KotlinLexer()
    code = (
        'class ContactService {\n'
        '  companion object {\n'
        '    val default = Contact("", listOf(), listOf(), listOf())\n'
        '  }\n'
        '}\n'
        '\n'
        'class Country(val name : String)\n'
    )
    tokens = list(lexer.get_tokens_unprocessed(code))
    pairs = [(tok, val) for _, tok, val in tokens]
    # After the class containing the anonymous companion object ends, the
    # following class declaration must still be a Name.Class, not be polluted
    # into some other token, and the whole input must be reconstructed exactly
    # from the token values (no source text is lost).
    assert not any(tok is Error for tok, _ in pairs)
    assert (Name.Class, 'Country') in pairs
    assert ''.join(val for _, val in pairs) == code


def test_kotlin_named_companion_object():
    lexer = KotlinLexer()
    code = 'companion object Factory { fun foo() = 42 }'
    tokens = list(lexer.get_tokens_unprocessed(code))
    pairs = [(tok, val) for _, tok, val in tokens]
    # A named companion object keeps its existing behavior: the companion name
    # is still a Name.Class (like any class/object name), the braces stay
    # Punctuation, there is no Error, and the body tokenizes in the root state.
    assert not any(tok is Error for tok, _ in pairs)
    assert (Name.Class, 'Factory') in pairs
    assert (Punctuation, '{') in pairs
    assert (Punctuation, '}') in pairs
    assert (Keyword.Declaration, 'fun') in pairs
    assert (Name.Function, 'foo') in pairs
    assert ''.join(val for _, val in pairs) == code


def test_kotlin_named_companion_object_nested_in_class():
    lexer = KotlinLexer()
    code = (
        'class Outer {\n'
        '  companion object Factory {\n'
        '    fun foo() = 42\n'
        '  }\n'
        '}\n'
    )
    tokens = list(lexer.get_tokens_unprocessed(code))
    pairs = [(tok, val) for _, tok, val in tokens]
    # Both the outer class name and the nested named companion name remain
    # Name.Class; every brace is Punctuation; there is no Error; and the whole
    # input is reconstructed exactly from the token values (no text is lost).
    assert not any(tok is Error for tok, _ in pairs)
    assert (Name.Class, 'Outer') in pairs
    assert (Name.Class, 'Factory') in pairs
    braces = [tok for tok, val in pairs if val in '{}']
    assert braces and all(tok is Punctuation for tok in braces)
    assert ''.join(val for _, val in pairs) == code
