"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import (Error, Keyword, Name, Number, Operator, Punctuation,
                            Text, Whitespace)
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
    """The ``{`` of an anonymous ``companion object`` must end the state that
    is still waiting for a class name, so that the following tokens are lexed
    normally instead of being treated as the class name."""
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens_unprocessed('companion object { val x = 1 }'))
    assert toks == [
        (0, Keyword.Declaration, 'companion'),
        (9, Whitespace, ' '),
        (10, Keyword.Declaration, 'object'),
        (16, Whitespace, ' '),
        (17, Punctuation, '{'),
        (18, Whitespace, ' '),
        (19, Keyword.Declaration, 'val'),
        (22, Whitespace, ' '),
        (23, Name.Variable, 'x'),
        (24, Whitespace, ' '),
        (25, Operator, '='),
        (26, Whitespace, ' '),
        (27, Number, '1'),
        (28, Whitespace, ' '),
        (29, Punctuation, '}'),
    ]


def test_kotlin_anonymous_companion_object_followed_by_class():
    """After an anonymous ``companion object`` and its enclosing class end, the
    next class declaration's name must still be lexed as a class name, and no
    source text may be lost."""
    lexer = KotlinLexer()
    text = (
        'class Outer {\n'
        '    companion object {\n'
        '        val x = 1\n'
        '    }\n'
        '}\n'
        '\n'
        'class Next {\n'
        '    val y = 2\n'
        '}\n'
    )
    toks = list(lexer.get_tokens_unprocessed(text))
    # The tokens must reconstruct the source exactly.
    assert ''.join(val for _, _, val in toks) == text
    # The following declaration's name must not be polluted by the previous
    # companion object's state.
    assert [(tok, val) for _, tok, val in toks if val == 'Next'] == \
        [(Name.Class, 'Next')]
    assert not any(tok is Error for _, tok, _ in toks)


def test_kotlin_named_companion_object_keeps_class_name():
    """A named ``companion object`` keeps its name as ``Name.Class`` (as does a
    regular ``class`` name), and its nesting/closing punctuation must not
    regress to ``Error`` tokens."""
    lexer = KotlinLexer()
    text = (
        'class Foo {\n'
        '    companion object Factory {\n'
        '        fun create(): Factory = Factory()\n'
        '    }\n'
        '}\n'
    )
    toks = list(lexer.get_tokens_unprocessed(text))
    # The declaration names are class names; later references to ``Factory``
    # (return type and constructor call) are plain names.
    assert [(tok, val) for _, tok, val in toks
            if tok == Name.Class and val in ('Foo', 'Factory')] == \
        [(Name.Class, 'Foo'), (Name.Class, 'Factory')]
    assert ''.join(val for _, _, val in toks) == text
    assert not any(tok is Error for _, tok, _ in toks)


def test_kotlin_companion_object_states_in_one_file():
    """Anonymous and named ``companion object`` declarations, together with a
    following declaration in the same source, must all be lexed correctly."""
    lexer = KotlinLexer()
    text = (
        'class Outer {\n'
        '    companion object { fun make() {} }\n'
        '}\n'
        '\n'
        'class Holder {\n'
        '    companion object Named { val x = 1 }\n'
        '}\n'
        '\n'
        'class After { val y = 2 }\n'
    )
    toks = list(lexer.get_tokens_unprocessed(text))
    assert ''.join(val for _, _, val in toks) == text
    assert not any(tok is Error for _, tok, _ in toks)
    tok_by_value = {val: tok for _, tok, val in toks}
    # The anonymous companion's ``{`` ends the class-name state, so its body is
    # lexed normally and ``make`` is a function name.
    assert tok_by_value['make'] == Name.Function
    # The named companion keeps its name as a class name, and the following
    # declaration's name is not polluted.
    assert tok_by_value['Named'] == Name.Class
    assert tok_by_value['After'] == Name.Class
