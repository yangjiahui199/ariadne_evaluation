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

## Display Spec

Every parameter exposes a read-only {attr}`Parameter.spec` attribute: the
single canonical spelling Click uses when it needs a display name for a
parameter. It is separate from the Python argument name used to bind the
parameter to a callback.

- For an option, `spec` is the primary declaration with the longest prefix
  (`--verbose` wins over `-v`); when prefixes tie, the first declared
  spelling is kept. Boolean flags with distinct on/off spellings use the
  positive spelling, and an explicit callback name never participates in
  the selection. Without a primary declaration, it falls back to the
  internal name.
- For an argument, `spec` is the explicit {attr}`Parameter.metavar` if set,
  otherwise the upper-cased internal name. It carries no optional, repeat,
  or deprecation markers.

`spec` is the bare spelling used in error messages and deprecation hints.
The help page left column is provided by {meth}`Parameter.get_help_spec`,
which renders the full display: options keep their aliases, value
placeholder, and double-flag format, while arguments render the formatted
metavar with any applicable markers.

```{versionchanged} 8.6.0
`Parameter.human_readable_name` is deprecated and will be removed in Click 9.0.
Use {attr}`Parameter.spec` instead.
```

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
