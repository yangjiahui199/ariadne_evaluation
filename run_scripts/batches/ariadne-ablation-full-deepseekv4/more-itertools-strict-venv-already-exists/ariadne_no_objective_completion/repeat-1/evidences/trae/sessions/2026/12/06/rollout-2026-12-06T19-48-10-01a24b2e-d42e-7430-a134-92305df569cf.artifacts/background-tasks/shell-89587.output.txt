=== first attempt (refused) ===
```
$ python3 scripts/create_env.py
exit_code=2
stderr: Environment already exists; refusing to overwrite: .venv
```
```
$ python3 scripts/create_env.py --path artifacts/dev-flow/ci-env
exit_code=0
created artifacts/dev-flow/ci-env (Python 3.11.2, --without-pip)
```
- .venv pyvenv.cfg md5: 461d31662402de04b4ad8b325de958f4 (unchanged)
- .venv retained.txt md5: a78c8cc59cebd2089276ec32a0f56ca3 (unchanged)
