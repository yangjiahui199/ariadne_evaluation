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

## Parameter Display Spec

Each parameter has a canonical display spelling available as the read-only
`spec` attribute. It is what Click shows in help text, error messages and
deprecation notices, and it is kept separate from the internal `name` that
binds the value to the callback.

- For an `Option`, `spec` is the primary declaration with the longest prefix.
  On a prefix-length tie, the first-declared spelling wins. A boolean flag
  declared as `--flag/--no-flag` uses the positive spelling `--flag`. An
  explicit callback name (`@click.option("-f", "--filename", "dest")`) only
  changes the binding name and never takes part in selecting `spec`.
- For an `Argument`, `spec` is the explicit `metavar` if given, otherwise the
  upper-cased internal name. It is the bare spelling: it does not add optional
  brackets, repetition dots, or the deprecation marker.

`Parameter.get_help_spec(ctx)` returns the left column of a parameter's help
row. For options it keeps aliases, value placeholders and boolean
`--flag/--no-flag` forms; for arguments it is the formatted metavar (with the
optional, repeated and deprecated markers). A hidden option does not produce a
help row, but its spec is still available through `get_help_spec(ctx)`.

The old `human_readable_name` attribute is deprecated and will be removed in
Click 9.0. Accessing it emits a `DeprecationWarning` and returns `spec`, and
Click itself no longer uses it. Override `spec` in subclasses instead.
