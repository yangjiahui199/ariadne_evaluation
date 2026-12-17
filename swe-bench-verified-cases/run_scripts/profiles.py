"""Local installation profiles; official test requirements remain unchanged."""

import importlib.util
from pathlib import Path
import re
import shlex

from run_scripts.common import ROOT, BenchmarkError

RECIPE_REVISION = '726c5461e2ef52d83cf1ea2107870a8bb3328d57'
GRADING_REVISION = '02e7a74ffd0b707aab73d203fe87bdc7c76afc8e'
spec = importlib.util.spec_from_file_location('local_official_recipes', ROOT / 'run_scripts/depends/recipe-source/python_constants.py')
recipes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipes)

PARSERS = {
    'astropy/astropy': 'parse_log_astropy', 'django/django': 'parse_log_django',
    'matplotlib/matplotlib': 'parse_log_matplotlib', 'mwaskom/seaborn': 'parse_log_seaborn',
    'pydata/xarray': 'parse_log_xarray', 'pylint-dev/pylint': 'parse_log_pylint',
    'pytest-dev/pytest': 'parse_log_pytest', 'scikit-learn/scikit-learn': 'parse_log_scikit',
    'sphinx-doc/sphinx': 'parse_log_sphinx', 'sympy/sympy': 'parse_log_sympy',
    'psf/requests': 'parse_log_requests', 'pallets/flask': 'parse_log_flask',
}


def patch_files(patch):
    files = []
    for line in patch.splitlines():
        if line.startswith('diff --git '):
            parts = shlex.split(line)
            path = parts[3].removeprefix('b/')
            if path.startswith('/') or '..' in Path(path).parts:
                raise BenchmarkError(f'Unsafe patch path: {path}')
            if path not in files:
                files.append(path)
    return files


def test_directives(row):
    # The Python harness selects files changed by the official test patch.
    files = [name for name in patch_files(row['test_patch']) if name.endswith('.py')]
    if row['repo'] == 'django/django':
        files = [name.removeprefix('tests/').removesuffix('.py').replace('/', '.') for name in files]
    return files


def profile(row):
    repo, version = row['repo'], row['version']
    if repo not in PARSERS:
        raise BenchmarkError(f'No local adapter for {repo}')
    official = recipes.MAP_REPO_VERSION_TO_SPECS_PY.get(repo, {}).get(version)
    if official is None:
        raise BenchmarkError(f'No pinned official recipe for {repo} {version}')
    python = '3.9'
    if (repo == 'django/django' and float(version) >= 4.2) or (
        repo == 'sphinx-doc/sphinx' and float(version) >= 7
    ) or (repo == 'pytest-dev/pytest' and float(version) >= 7):
        python = '3.11'
    common = ['setuptools==69.5.1', 'wheel==0.43.0', 'packaging==23.2', 'pytest==7.4.4']
    requirements = []
    if repo == 'django/django':
        requirements = ['asgiref==3.8.1' if float(version) >= 4 else 'asgiref==3.4.1',
                        'sqlparse==0.4.4', 'pytz==2024.2', 'Pillow==9.5.0',
                        'jinja2==3.0.3', 'markupsafe==2.0.1', 'tblib==1.7.0',
                        'python-memcached==1.62', 'PyYAML==6.0.1', 'requests==2.32.3']
        if python == '3.9' and float(version) >= 4:
            requirements.append('tzdata==2024.2')
    elif repo == 'sphinx-doc/sphinx':
        requirements = ['flit_core==3.9.0', 'babel==2.16.0', 'imagesize==1.4.1',
                        'snowballstemmer==2.2.0', 'pygments==2.18.0', 'requests==2.32.3',
                        'alabaster==0.7.12' if float(version) < 3.4 else 'alabaster==0.7.16',
                        'html5lib==1.1', 'cython==0.29.36']
        requirements += ['jinja2==3.1.4', 'docutils==0.20.1',
            'sphinxcontrib-applehelp==1.0.8', 'sphinxcontrib-devhelp==1.0.6',
            'sphinxcontrib-htmlhelp==2.0.5', 'sphinxcontrib-qthelp==1.0.7',
            'sphinxcontrib-serializinghtml==1.1.9', 'sphinxcontrib-jsmath==1.0.1'] if float(version) >= 7 else [
            'jinja2==3.0.3', 'markupsafe==2.0.1', 'docutils==0.16',
            'sphinxcontrib-applehelp==1.0.4', 'sphinxcontrib-devhelp==1.0.2',
            'sphinxcontrib-htmlhelp==2.0.1', 'sphinxcontrib-qthelp==1.0.3',
            'sphinxcontrib-serializinghtml==1.1.9', 'sphinxcontrib-jsmath==1.0.1']
    elif repo == 'pytest-dev/pytest':
        common.remove('pytest==7.4.4')
        requirements = ['setuptools_scm==7.1.0', 'attrs==23.2.0', 'pluggy==1.3.0',
                        'iniconfig==2.0.0', 'py==1.11.0', 'hypothesis==6.92.1',
                        'mock==5.1.0', 'requests==2.32.3', 'xmlschema==2.5.1',
                        'tomli==2.0.1', 'exceptiongroup==1.2.2']
        if float(version) < 7:
            requirements.remove('pluggy==1.3.0')
            requirements.remove('hypothesis==6.92.1')
            requirements += ['pluggy==0.13.1', 'hypothesis==5.49.0', 'more-itertools==8.14.0', 'toml==0.10.2']
    elif repo == 'sympy/sympy':
        requirements = ['mpmath==1.3.0', 'flake8==7.1.1']
    elif repo == 'pylint-dev/pylint':
        # The selected 2.15 development commit requires astroid<=2.12.0-dev0;
        # later astroid and tomlkit releases change namespace/config behavior.
        requirements = ['astroid==2.11.6', 'isort==5.13.2', 'mccabe==0.7.0',
                        'tomlkit==0.10.2', 'dill==0.3.6', 'platformdirs==3.0.0',
                        'lazy-object-proxy==1.9.0', 'wrapt==1.14.1', 'tomli==2.0.1',
                        'setuptools_scm==7.1.0', 'gitpython==3.1.43']
        requirements.append('py==1.11.0')
        requirements.append('toml==0.10.2')
    elif repo == 'astropy/astropy':
        requirements = ['numpy==1.23.5', 'scipy==1.10.1', 'cython==0.29.36',
                        'pyerfa==2.0.1.5', 'PyYAML==6.0.1', 'astropy-iers-data==0.2024.12.9.0.36.21',
                        'pytest-astropy==0.11.0', 'pytest-astropy-header==0.2.2',
                        'pytest-doctestplus==1.2.1', 'pytest-remotedata==0.4.1',
                        'setuptools_scm==7.1.0', 'extension-helpers==1.1.1']
    elif repo == 'scikit-learn/scikit-learn':
        old = float(version) < 1
        requirements = ['numpy==1.19.5' if old else 'numpy==1.24.4',
                        'scipy==1.5.4' if old else 'scipy==1.10.1',
                        'cython==0.29.36', 'joblib==1.3.2', 'threadpoolctl==3.2.0',
                        'pandas==1.3.5' if old else 'pandas==1.5.3',
                        'matplotlib==3.3.4' if old else 'matplotlib==3.7.3']
    elif repo == 'matplotlib/matplotlib':
        requirements = ['numpy==1.23.5', 'Pillow==9.5.0', 'cycler==0.12.1',
                        'kiwisolver==1.4.5', 'python-dateutil==2.9.0.post0',
                        'pyparsing==3.1.2', 'fonttools==4.47.2', 'setuptools_scm==7.1.0',
                        'contourpy==1.1.1', 'certifi==2024.12.14']
        requirements.append('pybind11==2.11.1')
        if float(version) >= 3.7 and python == '3.9':
            requirements.append('importlib_resources==6.1.1')
    elif repo == 'mwaskom/seaborn':
        requirements = ['flit_core==3.9.0', 'numpy==1.23.5', 'scipy==1.10.1', 'pandas==1.5.3',
                        'matplotlib==3.6.3', 'patsy==0.5.6', 'statsmodels==0.14.1']
    elif repo == 'pydata/xarray':
        requirements = ['numpy==1.23.5', 'pandas==1.3.5', 'scipy==1.10.1',
                        'pint==0.17',
                        'setuptools_scm==7.1.0', 'dask==2022.12.1', 'toolz==0.12.0',
                        'bottleneck==1.3.8', 'netCDF4==1.6.5', 'h5netcdf==1.3.0',
                        'cftime==1.6.3', 'fsspec==2023.12.2', 'zarr==2.16.1', 'numcodecs==0.11.0']
    elif repo == 'psf/requests':
        requirements = ['urllib3==1.26.20', 'idna==3.10', 'chardet==4.0.0',
                        'certifi==2024.12.14', 'pytest-httpbin==2.1.0', 'pytest-mock==3.12.0']
    elif repo == 'pallets/flask':
        requirements = ['werkzeug==2.3.7', 'jinja2==3.0.3', 'itsdangerous==2.1.2',
                        'click==8.1.7', 'blinker==1.7.0', 'markupsafe==2.0.1']
    directives = test_directives(row)
    if repo == 'django/django':
        test_command = ['python', 'tests/runtests.py', '--verbosity', '2', '--settings=test_sqlite', '--parallel', '1', *directives]
    elif repo == 'sympy/sympy':
        test_command = ['python', 'bin/test', '-C', '--verbose', *directives]
    else:
        test_command = ['python', '-m', 'pytest', '-rA', '--color=no', *directives]
        if repo == 'astropy/astropy':
            test_command[3:3] = ['-vv', '-o', 'console_output_style=classic']
    result = {
        'backend': 'local', 'python': python, 'upstream_python': official['python'],
        'requirements': common + requirements, 'install_editable': True,
        'test_command': test_command, 'official_test_command': official['test_cmd'],
        'log_parser': PARSERS[repo], 'test_files': patch_files(row['test_patch']),
        'test_timeout_seconds': 600, 'install_timeout_seconds': 900,
        'recipe_revision': RECIPE_REVISION, 'grading_revision': GRADING_REVISION,
        'project_version_override': version + '.0' if repo == 'pytest-dev/pytest' else None,
        'adaptation': 'Local Python/venv and pinned pip dependencies replace environment activation; official test files and F2P/P2P lists are unchanged.',
    }
    if repo == 'django/django':
        result['log_normalization'] = 'django_unittest_identifier_aliases'
    elif repo == 'pylint-dev/pylint':
        # Astroid resolves checker files against sys.path. Setuptools' default
        # editable import hook omits the source directory from that path.
        result['editable_mode'] = 'compat'
    elif repo in {'matplotlib/matplotlib', 'mwaskom/seaborn', 'pydata/xarray'}:
        result['test_command'][3:3] = ['-vv', '-o', 'console_output_style=classic']
        result['log_normalization'] = 'pytest_verbose_status_aliases'
    return result
