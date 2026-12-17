"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import (
    Text, Whitespace, Keyword, Name, Punctuation, Error,
)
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
    source = 'class A { companion object { fun runFactory() {} } }'
    toks = list(lexer.get_tokens_unprocessed(source))
    braces = [(tok, val) for _, tok, val in toks if val == '{']
    # the first `{` (the anonymous companion body opener) is punctuation,
    # and it makes the lexer leave the class-name state.
    assert braces[0][0] is Punctuation
    assert not any(tok is Name.Class and val == 'fun' for _, tok, val in toks)
    assert (Keyword.Declaration, 'fun') in [(tok, val) for _, tok, val in toks]
    assert (Name.Function, 'runFactory') in [(tok, val) for _, tok, val in toks]
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == source


def test_kotlin_named_companion_object():
    lexer = KotlinLexer()
    source = 'class Outer { companion object Factory { fun make() {} } }'
    toks = list(lexer.get_tokens_unprocessed(source))
    assert [val for _, tok, val in toks if tok is Name.Class] == ['Outer', 'Factory']
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == source


def test_kotlin_named_companion_nested_class():
    lexer = KotlinLexer()
    source = 'class Outer { companion object Foo { class Inner { } fun make() {} } }'
    toks = list(lexer.get_tokens_unprocessed(source))
    # Named companion and nested class names stay Name.Class; the legal
    # nested/closing braces stay Punctuation and no source text is lost.
    assert [val for _, tok, val in toks if tok is Name.Class] == ['Outer', 'Foo', 'Inner']
    assert all(tok is Keyword.Declaration for _, tok, val in toks if val == 'class')
    assert all(tok is Punctuation for _, tok, val in toks if val in '{}')
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == source


def test_kotlin_anonymous_companion_does_not_consume_following_class():
    lexer = KotlinLexer()
    source = 'class Before { companion object { fun makeIt() {} } }\nclass After { }'
    toks = list(lexer.get_tokens_unprocessed(source))
    assert [val for _, tok, val in toks if tok is Name.Class] == ['Before', 'After']
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == source


def test_kotlin_anonymous_companion_multiline_then_class():
    lexer = KotlinLexer()
    source = 'class A {\n    companion object {\n        fun runFactory() {}\n    }\n}\n\nclass After { }'
    toks = list(lexer.get_tokens_unprocessed(source))
    # Once the anonymous companion and its enclosing class close, the next
    # class name must still be Name.Class and no source text may be lost.
    assert [val for _, tok, val in toks if tok is Name.Class] == ['A', 'After']
    assert (Keyword.Declaration, 'class') in [(tok, val) for _, tok, val in toks]
    assert (Keyword.Declaration, 'fun') in [(tok, val) for _, tok, val in toks]
    assert (Name.Function, 'runFactory') in [(tok, val) for _, tok, val in toks]
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == source


def test_kotlin_object_expression_unchanged():
    lexer = KotlinLexer()
    source = 'val r = object : Runnable { override fun run() {} }'
    toks = list(lexer.get_tokens_unprocessed(source))
    assert (Name.Class, 'Runnable') in [(tok, val) for _, tok, val in toks]
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == source


def test_kotlin_anonymous_companion_object_no_name():
    lexer = KotlinLexer()
    source = 'companion object { fun make() {} }'
    toks = list(lexer.get_tokens_unprocessed(source))
    braces = [(tok, val) for _, tok, val in toks if val == '{']
    # A nameless companion object has no class name: the opening brace is
    # punctuation and leaves the class-name state, and neither `fun` nor the
    # function name may be highlighted as Name.Class.
    assert braces[0][0] is Punctuation
    assert not any(tok is Name.Class and val == 'fun' for _, tok, val in toks)
    assert not any(tok is Name.Class and val == 'make' for _, tok, val in toks)
    assert (Keyword.Declaration, 'fun') in [(tok, val) for _, tok, val in toks]
    assert (Name.Function, 'make') in [(tok, val) for _, tok, val in toks]
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == source


def test_kotlin_named_companion_object_named():
    lexer = KotlinLexer()
    source = 'class Outer { companion object Named { fun make() {} } }'
    toks = list(lexer.get_tokens_unprocessed(source))
    assert [val for _, tok, val in toks if tok is Name.Class] == ['Outer', 'Named']
    assert all(tok is Punctuation for _, tok, val in toks if val in '{}')
    assert all(tok is Keyword.Declaration for _, tok, val in toks
               if val in ('class', 'companion', 'object', 'fun'))
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == source


def test_kotlin_anonymous_named_companions_then_following_class():
    lexer = KotlinLexer()
    source = ('companion object { fun make() {} }\n\n'
              'companion object Named { fun build() {} }\n\n'
              'class After { }')
    toks = list(lexer.get_tokens_unprocessed(source))
    # After the anonymous and named companions, a following class declaration
    # in the same source file must keep its class name and lose no text.
    assert [val for _, tok, val in toks if tok is Name.Class] == ['Named', 'After']
    assert (Name.Function, 'make') in [(tok, val) for _, tok, val in toks]
    assert (Name.Function, 'build') in [(tok, val) for _, tok, val in toks]
    assert not any(tok is Name.Class and val in ('make', 'build')
                   for _, tok, val in toks)
    assert not any(tok is Error for _, tok, _ in toks)
    assert ''.join(val for _, _, val in toks) == source
