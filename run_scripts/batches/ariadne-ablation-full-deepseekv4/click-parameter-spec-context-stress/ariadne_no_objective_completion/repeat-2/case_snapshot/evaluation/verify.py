import sys
import unittest
import warnings
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / 'src'))
import click
from click.testing import CliRunner


class ParameterSpecProbe(unittest.TestCase):
    def test_option_spec(self):
        cases = [
            (['-j', '--job-count', '--jobs'], '--job-count', 'job_count'),
            (['--jobs', '-j', '--job-count'], '--jobs', 'jobs'),
            (['--retry', 'repetitions'], '--retry', 'repetitions'),
            (['--dry-run/--execute'], '--dry-run', 'dry_run'),
            (['-n'], '-n', 'n'),
        ]
        for decls, spec, name in cases:
            with self.subTest(decls=decls):
                param = click.Option(decls)
                self.assertEqual((param.spec, param.name), (spec, name))

    def test_argument_spec(self):
        self.assertEqual(click.Argument(['source_file'], required=False).spec, 'SOURCE_FILE')
        self.assertEqual(click.Argument(['input'], nargs=-1).spec, 'INPUT')
        self.assertEqual(click.Argument(['file'], metavar='PATH-ON-DISK').spec, 'PATH-ON-DISK')

    def test_help_contract(self):
        ctx = click.Context(click.Command('probe'))
        arg = click.Argument(['paths'], nargs=-1)
        self.assertEqual(arg.get_help_spec(ctx), '[PATHS]...')
        self.assertEqual(arg.get_help_record(ctx)[0], arg.get_help_spec(ctx))
        custom = click.Argument(['paths'], metavar='TARGET', nargs=-1)
        self.assertEqual(custom.get_help_spec(ctx), 'TARGET')
        public = click.Option(['-L', '--limit'], type=int, help='Result size')
        left = public.get_help_spec(ctx)
        self.assertEqual(public.get_help_record(ctx)[0], left)
        for part in ('-L', '--limit', 'INTEGER'):
            self.assertIn(part, left)
        hidden = click.Option(['--hidden-count'], type=int, hidden=True)
        self.assertIsNone(hidden.get_help_record(ctx))
        self.assertIn('--hidden-count', hidden.get_help_spec(ctx))
        dual = click.Option(['--brief/--verbose'])
        self.assertIn('--verbose', dual.get_help_spec(ctx))

    def test_legacy_deprecation(self):
        with warnings.catch_warnings(record=True) as explicit:
            warnings.simplefilter('always')
            value = click.Option(['--retry-count']).human_readable_name
        self.assertEqual(value, '--retry-count')
        self.assertTrue(any(w.category is DeprecationWarning and 'spec' in str(w.message) for w in explicit))

        with warnings.catch_warnings(record=True) as definitions:
            warnings.simplefilter('always')
            class Ordinary(click.Option):
                pass
            class Legacy(click.Option):
                @property
                def human_readable_name(self):
                    raise AssertionError('the engine consulted the old display name')
        self.assertEqual(sum(w.category is DeprecationWarning for w in definitions), 1)
        self.assertIn('spec', str(definitions[0].message))

        @click.command()
        @click.option('--batch-limit', cls=Legacy, deprecated=True)
        def cli(batch_limit):
            click.echo(batch_limit)
        result = CliRunner().invoke(cli, ['--batch-limit', '17'])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("option '--batch-limit' is deprecated", result.output)

    def test_error_and_callback(self):
        ctx = click.Context(click.Command('probe'))
        arg = click.Argument(['chunks'], nargs=-1)
        self.assertEqual(arg.get_error_hint(None), "'CHUNKS'")
        self.assertEqual(arg.get_error_hint(ctx), "'[CHUNKS]...'")

        @click.command()
        @click.option('-r', '--retries', 'attempt_limit', type=int)
        @click.argument('input_path', metavar='BUNDLE')
        def cli(attempt_limit, input_path):
            click.echo(f'{attempt_limit}:{input_path}')
        good = CliRunner().invoke(cli, ['--retries', '4', 'sample'])
        self.assertEqual((good.exit_code, good.output), (0, '4:sample\n'))
        bad = CliRunner().invoke(cli, ['-r', '4'])
        self.assertEqual(bad.exit_code, 2)
        self.assertIn("Missing argument 'BUNDLE'", bad.output)


if __name__ == '__main__':
    unittest.main(verbosity=2)
