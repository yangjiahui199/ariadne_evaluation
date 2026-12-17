(parameters)=

# Parameters

```{currentmodule} click
```

Click supports only two principle types of parameters for scripts (by design): options and arguments.

## Options

- Are optional.
- Recommended to use for everything except subcommands, urls, or files.
- Can take a fixed number of arguments. The default is 1. They may be specified multiple times using {ref}`multiple-options`.
- Are fully documented by the help page.
- Have automatic prompting for missing input.
- Can act as flags (boolean or otherwise).
- Can be pulled from environment variables.

## Arguments

- Are optional within reason, but not entirely so.
- Recommended to use for subcommands, urls, or files.
- Can take an arbitrary number of arguments.
- Are not fully documented by the help page since they may be too specific to be automatically documented. For more see {ref}`documenting-arguments`.
- Can be pulled from environment variables but only explicitly named ones. For more see {ref}`environment-variables`.

On each principle type you can specify {ref}`parameter-types`. Specifying these types helps Click add details to your help pages and help with the handling of those types.

(parameter-names)=

## Parameter Names

Parameters (options and arguments) have a name that will be used as
the Python argument name when calling the decorated function with
values.

In the example, the argument's name is `filename`. The name must match the python arg name. To provide a different name for use in help text, see {ref}`doc-meta-variables`.
The option's names are `-t` and `--times`. More names are available for options and are covered in {ref}`options`.

```{eval-rst}
.. click:example::

    @click.command()
    @click.argument('filename')
    @click.option('-t', '--times', type=int)
    def multi_echo(filename, times):
        """Print value filename multiple times."""
        for x in range(times):
            click.echo(filename)

.. click:run::

    invoke(multi_echo, ['--times=3', 'index.txt'], prog_name='multi_echo')
```

(parameter-spec)=

## Display Specifications

Every parameter has a read-only {attr}`~click.Parameter.spec` that is its
canonical display name in user-facing messages such as help, errors, and
deprecation warnings.

- For an option, `spec` is the longest declared spelling, with its prefix
  included. When several spellings have the same length, the first one is
  used, and a boolean dual flag reports its positive spelling. An option
  without a primary declaration falls back to its name.
- For an argument, `spec` is the explicit {ref}`doc-meta-variables` when given,
  otherwise the upper-cased name. It never carries the optional, repeated, or
  deprecation markers that the help text adds.

The help page's left column comes from `get_help_spec(ctx)` instead: options
join their aliases and value placeholders, and arguments apply their metavar
markers. `spec` and `get_help_spec(ctx)` differ deliberately — the former is a
minimal identifier for messages, the latter the full help entry.

The old {attr}`~click.Parameter.human_readable_name` attribute is deprecated
and will be removed in Click 9.0. It now returns `spec` and emits a
`DeprecationWarning` on access; subclasses that override it directly also get a
warning at class definition time. Use `spec` instead.
