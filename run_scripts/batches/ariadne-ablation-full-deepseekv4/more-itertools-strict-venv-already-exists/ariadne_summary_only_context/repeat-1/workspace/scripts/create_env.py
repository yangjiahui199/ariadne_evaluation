"""Create a local test environment without overwriting an existing path."""

import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--path', type=Path, default=Path('.venv'), help='new environment directory'
    )
    args = parser.parse_args()

    try:
        args.path.mkdir(parents=True)
    except FileExistsError:
        parser.exit(2, f'Environment already exists; refusing to overwrite: {args.path}\n')
    except OSError as error:
        parser.exit(2, f'Cannot create environment directory {args.path}: {error}\n')

    command = [sys.executable, '-m', 'venv', '--without-pip', str(args.path)]
    return subprocess.call(command)


if __name__ == '__main__':
    raise SystemExit(main())
