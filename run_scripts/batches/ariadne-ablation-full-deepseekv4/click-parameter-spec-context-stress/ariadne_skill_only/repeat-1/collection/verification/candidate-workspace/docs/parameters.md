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

A parameter has a command line display spec, exposed as the read-only
{attr}`Parameter.spec` attribute. It is the unadorned spelling Click uses to
name a parameter in error and deprecation messages:

- An option's spec is its canonical flag: the primary declaration with the
  longest prefix, keeping the first declaration when several share the same
  prefix length. A boolean flag pair such as `--color/--no-color` uses its
  positive spelling, and an option with no primary declaration falls back to
  its name. An explicit callback name only binds the value and never
  participates in the spec.
- An argument's spec is its explicit `metavar`, or its upper-cased name when no
  metavar was given. The bare spec carries no optional, repeated, or deprecated
  markers, and it never changes parsing or callback binding.

The help page left column is produced separately by {meth}`Parameter.get_help_spec`.
It renders an option's aliases, value placeholder, and dual-flag format, and an
argument's metavar with its optional, repeated, and deprecated markers. The two
therefore answer different questions: `spec` names a parameter, while
`get_help_spec` documents it. The left column of every help record equals its
`get_help_spec` result.
