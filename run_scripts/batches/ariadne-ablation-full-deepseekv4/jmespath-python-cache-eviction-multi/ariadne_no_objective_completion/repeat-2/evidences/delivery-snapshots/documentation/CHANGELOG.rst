Unreleased
==========

* The parser cache is now evicted FIFO and stays bounded: it keeps the
  existing default limit of 512 entries, evicts only the oldest inserted
  entry when full (never a bulk clear), and a cache hit returns the cached
  result directly without promoting the entry's priority — the insertion
  order is unchanged, so the entry is not moved to the newest position.
  Eviction is treated as an optimization: if a race occurs while evicting
  (the oldest entry already removed by a concurrent parse, the cache changed
  size during iteration, or the cache was emptied), ``parse()`` still
  returns the parsed result for the expression, does not cache that result,
  and does not propagate the race exception (``KeyError`` or
  ``RuntimeError``) to the caller, so a failed eviction never grows the
  cache past its 512-entry limit.

  Compatibility examples::

      from jmespath import parser
      p = parser.Parser()

      # A cache hit reuses the same cached object (no re-parse).
      assert p.parse('foo') is p.parse('foo')

      # After a failed eviction, parse() still returns the correct result;
      # re-parsing the same expression gives an equivalent result.
      first = p.parse('foo')
      second = p.parse('foo')
      assert first.parsed == second.parsed


1.0.1
=====

* Add support for Python 3.11
  (`issue #285 <https://github.com/jmespath/jmespath.py/issues/285>`__)
* Fix boolean correctness for floats
  (`issue #281 <https://github.com/jmespath/jmespath.py/issues/281>`__)
* Fix Python 3.9 warning about random sampling used in parser cache.
  (`issue #216 <https://github.com/jmespath/jmespath.py/issues/216>`__)
* Fix Python 3.8 warning for type comparisons
  (`issue #210 <https://github.com/jmespath/jmespath.py/issues/268>`__)


1.0.0
=====

* Drop support for Python versions less than 3.7 (including Python 2).
  (`issue 268 <https://github.com/jmespath/jmespath.py/issues/268>`__)


0.10.0
======

* Python 2.6 and 3.3 have reached end-of-life and have been deprecated.
  (`issue 175 <https://github.com/jmespath/jmespath.py/issues/175>`__)
* Fix race condition when clearing cached parsed expressions.
  (`issue 197 <https://github.com/jmespath/jmespath.py/pull/197>`__)


0.9.5
=====

* Fix syntax warnings on python 3.8
  (`issue 187 <https://github.com/jmespath/jmespath.py/issues/187>`__)


0.9.4
=====

* Fix ``min_by``/``max_by`` with empty lists
  (`issue 151 <https://github.com/jmespath/jmespath.py/pull/151>`__)
* Fix reverse type for ``null`` type
  (`issue 145 <https://github.com/jmespath/jmespath.py/pull/145>`__)


0.9.3
=====

* Fix issue where long types in py2 and ``Decimal`` types
  were not being evaluated as numbers
  (`issue 125 <https://github.com/jmespath/jmespath.py/issues/125>`__)
* Handle numbers in scientific notation in ``to_number()`` function
  (`issue 120 <https://github.com/jmespath/jmespath.py/issues/120>`__)
* Fix issue where custom functions would override the function table
  of the builtin function class
  (`issue 133 <https://github.com/jmespath/jmespath.py/issues/133>`__)


0.9.2
=====

* Fix regression when using ordering comparators on strings
  (`issue 124 <https://github.com/jmespath/jmespath.py/issues/124>`__)


0.9.1
=====

* Raise LexerError on invalid numbers
  (`issue 98 <https://github.com/jmespath/jmespath.py/issues/98>`__)
* Add support for custom functions (#100)
  (`issue 100 <https://github.com/jmespath/jmespath.py/issues/100>`__)
* Fix ZeroDivisionError for built-in function avg() on empty lists (#115)
  (`issue 115 <https://github.com/jmespath/jmespath.py/issues/115>`__)
* Properly handle non numerical ordering operators (#117)
  (`issue 117 <https://github.com/jmespath/jmespath.py/issues/117>`__)


0.9.0
=====

* Add support for new lines with tokens in an expression
* Add support for `JEP 9 <http://jmespath.org/proposals/improved-filters.html>`__,
  which introduces "and" expressions, "unary" expressions, "not" expressions,
  and "paren" expressions
* Fix issue with hardcoded path in ``jp.py`` executable
  (`issue 90 <https://github.com/jmespath/jmespath.py/issues/90>`__,
   `issue 88 <https://github.com/jmespath/jmespath.py/issues/88>`__,
   `issue 82 <https://github.com/jmespath/jmespath.py/issues/82>`__)


0.8.0
=====

* Improve lexing performance (`issue 84 <https://github.com/jmespath/jmespath.py/pull/84>`__)
* Fix parsing error for multiselect lists (`issue 86 <https://github.com/jmespath/jmespath.py/issues/86>`__)
* Fix issue with escaping single quotes in literal strings (`issue 85 <https://github.com/jmespath/jmespath.py/issues/85>`__)
* Add support for providing your own dict cls to support
  ordered dictionaries (`issue 94 <https://github.com/jmespath/jmespath.py/pull/94>`__)
* Add map() function (`issue 95 <https://github.com/jmespath/jmespath.py/pull/95>`__)


0.7.1
=====

* Rename ``bin/jp`` to ``bin/jp.py``
* Fix issue with precedence when parsing wildcard
  projections
* Remove ordereddict and simplejson as py2.6 dependencies.
  These were never actually used in the jmespath code base,
  only in the unit tests.  Unittests requirements are handled
  via requirements26.txt.


0.7.0
=====

* Add support for JEP-12, raw string literals
* Support .whl files

0.6.2
=====

* Implement JEP-10, slice projections
* Fix bug with filter projection parsing
* Add ``to_array`` function
* Add ``merge`` function
* Fix error messages for function argument type errors
