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

## Display Spec

A parameter's *display spec* is the single canonical spelling Click shows for it
outside the help page, such as in deprecation warnings and context-free error
messages. It is available as the read-only {attr}`Parameter.spec` attribute.

- For an {class}`Option`, `spec` is its most explicit declaration: the spelling
  with the longest prefix (`--foo` over `-f`), the first declaration when
  prefixes tie, and the positive spelling of a boolean flag pair
  (`--flag/--no-flag` reports `--flag`). An explicit callback name remains only
  the binding name and never becomes the display spec.
- For an {class}`Argument`, `spec` is the explicit `metavar`, or the upper-cased
  internal name. It carries no `[..]`, `..`, or `!` markers.

```python
opt = click.Option(["-f", "--foo-bar"])
opt.spec  # "--foo-bar"

arg = click.Argument(["src"])
arg.spec  # "SRC"
```

The help page uses a separate, decorated spelling. Each parameter exposes
{attr}`Parameter.get_help_spec`, which returns the left column of its help
record; options keep their aliases, value placeholders, and boolean flag pairs,
while arguments use their formatted metavar. A hidden option still produces its
spec even though it has no help record.

```{versionchanged} 8.6.0
{attr}`Parameter.human_readable_name` is deprecated and will be removed in
Click 9.0. Accessing it emits a `DeprecationWarning` and returns
{attr}`Parameter.spec`; use `spec` instead.
```

