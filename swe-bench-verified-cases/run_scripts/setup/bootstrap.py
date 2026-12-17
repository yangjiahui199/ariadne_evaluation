#!/usr/bin/env python3
"""Install benchmark-owned tools and Python without changing system packages."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_scripts.common import ROOT, RUNTIME, BenchmarkError, base_env, run_logged, write_json
from run_scripts.environment import INDEX, UV

PYTHON_URL = 'https://repo.anaconda.com/pkgs/main/linux-64/python-3.9.20-he870216_1.conda'
DATASET_URL = 'https://hf-mirror.com/datasets/princeton-nlp/SWE-bench_Verified/resolve/c104f840cc67f8b6eec6f759ebc8b2693d585d4a/data/test-00000-of-00001.parquet?download=true'


def download(url, path, expected=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and (expected is None or hashlib.sha256(path.read_bytes()).hexdigest() == expected):
        return
    temporary = path.with_suffix(path.suffix + '.part')
    with urllib.request.urlopen(url, timeout=30) as response, temporary.open('wb') as output:
        shutil.copyfileobj(response, output)
    if expected and hashlib.sha256(temporary.read_bytes()).hexdigest() != expected:
        raise BenchmarkError(f'Download checksum mismatch: {url}')
    temporary.replace(path)


def install_tools(packages):
    run_logged([sys.executable, '-m', 'pip', 'install', '--target', str(RUNTIME / 'tools/python-tools'),
                '--upgrade', '--index-url', INDEX, '--no-cache-dir', '--no-deps', '--disable-pip-version-check', *packages],
               ROOT, RUNTIME / 'bootstrap/tools', env=base_env(RUNTIME / 'tmp'), timeout=900)


def python39():
    prefix = RUNTIME / 'pythons/cpython-3.9'
    if (prefix / 'bin/python').is_file():
        return prefix / 'bin/python'
    package = RUNTIME / 'tmp/python-3.9.20.conda'
    download(PYTHON_URL, package)
    with zipfile.ZipFile(package) as archive:
        name = next(name for name in archive.namelist() if name.startswith('pkg-') and name.endswith('.tar.zst'))
        compressed = RUNTIME / 'tmp/python-pkg.tar.zst'
        compressed.write_bytes(archive.read(name))
    plain = RUNTIME / 'tmp/python-pkg.tar'
    if shutil.which('zstd'):
        with plain.open('wb') as output:
            subprocess.run(['zstd', '-d', '--stdout', str(compressed)], stdout=output, check=True)
    else:
        install_tools(['zstandard==0.23.0'])
        sys.path.insert(0, str(RUNTIME / 'tools/python-tools'))
        import zstandard
        with compressed.open('rb') as source, plain.open('wb') as output:
            zstandard.ZstdDecompressor().copy_stream(source, output)
    prefix.mkdir(parents=True, exist_ok=True)
    with tarfile.open(plain) as archive:
        for member in archive:
            name = Path(member.name)
            if name.is_absolute() or '..' in name.parts:
                raise BenchmarkError(f'Unsafe package member: {name}')
            target = prefix / name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as source, target.open('wb') as output:
                    shutil.copyfileobj(source, output)
                target.chmod(member.mode & 0o777)
            elif member.issym():
                if Path(member.linkname).is_absolute() or not (target.parent / member.linkname).resolve().is_relative_to(prefix):
                    raise BenchmarkError(f'Unsafe package symlink: {name}')
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() or target.is_symlink():
                    target.unlink()
                target.symlink_to(member.linkname)
    run_logged([str(prefix / 'bin/python'), '-c', 'import ssl, sqlite3, ctypes; import sys; print(sys.version)'],
               ROOT, RUNTIME / 'bootstrap/python', env=base_env(RUNTIME / 'tmp'))
    write_json(RUNTIME / 'python-source.json', {'url': PYTHON_URL, 'sha256': hashlib.sha256(package.read_bytes()).hexdigest(),
                                              'prefix': str(prefix), 'validation_exit_code': 0})
    return prefix / 'bin/python'


def dataset_pool():
    output = RUNTIME / 'dataset-pool.jsonl'
    if output.is_file():
        return
    package = RUNTIME / 'tmp/source.parquet'
    download(DATASET_URL, package, 'a45b1fe4e2f0c8390b2b2938ac83e92ed5979000856808f3679c07812e9e6dcd')
    install_tools(['duckdb==1.3.2'])
    sys.path.insert(0, str(RUNTIME / 'tools/python-tools'))
    import duckdb
    db = duckdb.connect(':memory:')
    cur = db.execute('SELECT * EXCLUDE(file_row_number) FROM read_parquet(?, file_row_number=true) ORDER BY file_row_number', [str(package)])
    fields = [column[0] for column in cur.description]
    rows = [dict(zip(fields, values)) for values in cur.fetchall()]
    db.close()
    if len(rows) != 500:
        raise BenchmarkError('Replacement pool is not the pinned Verified 500-case test split')
    output.write_text(''.join(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n' for row in rows), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pool', action='store_true')
    args = parser.parse_args()
    for program in ['git', 'bwrap', 'ariadne', 'traex']:
        if not shutil.which(program):
            raise BenchmarkError(f'Required installed tool is missing: {program}')
    if not UV.is_file():
        install_tools(['uv==0.8.22'])
    interpreter = python39()
    if args.pool:
        dataset_pool()
    print(json.dumps({'backend': 'local', 'python39': str(interpreter), 'uv': str(UV),
                      'replacement_pool': (RUNTIME / 'dataset-pool.jsonl').is_file()}))


if __name__ == '__main__':
    raise SystemExit(main())
