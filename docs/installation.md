# Installation and package checks

The package requires Python 3.12 and declares `ortools==9.14.6206` as its runtime dependency. The distribution name is `volunteer-scheduler-demo`; the import is `volunteer_scheduler`, and the terminal command is `volunteer-scheduler`.

The commands below use Windows PowerShell. Use a Python 3.12 interpreter for the first command. The checked environment is Windows x64 with Python 3.12.14. Other operating systems have not been verified in this project.

## Install from a checkout

Run from the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\volunteer-scheduler.exe --help
.\.venv\Scripts\volunteer-scheduler.exe solve examples/basic.json --output schedule.json
.\.venv\Scripts\volunteer-scheduler.exe verify examples/basic.json schedule.json
```

Installation includes the rule JSON in the package. Running the installed command does not require `PYTHONPATH` or the `src` directory. Scenario and result paths are resolved from the current working directory. You can run elsewhere by supplying paths to the fictional examples.

The module form uses the same application:

```powershell
.\.venv\Scripts\python.exe -m volunteer_scheduler --help
```

If you activate the environment, `volunteer-scheduler` is available without its full path. The commands above use explicit paths so activation is not required.

## Run tests

After installation, from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
.\.venv\Scripts\python.exe -m pip check
```

The suite includes solver tests and requires the declared dependencies. Missing OR-Tools does not turn those tests into successful skips.

For a source edit to take effect in a regular installation, install again with `python -m pip install .` using the same environment. Tests run from a source checkout also exercise the CLI against its `src` tree. To check the installed distribution independently, place only `tests/` and `examples/` in another directory and run the tests there with the installed environment. That directory must not contain `src`.

## Build distributions

Use a development environment with the `build` frontend installed:

```powershell
python -m pip install build
python -m build
```

The build produces a source archive and a wheel under `dist/`. The wheel installs application modules and `config/rules.json`. The source archive also includes documentation, fictional examples, and tests through `MANIFEST.in`.

The build backend uses `setuptools` and the terminal entry point declared in [`pyproject.toml`](../pyproject.toml). This follows the [setuptools configuration guide](https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html) and its [package data documentation](https://setuptools.pypa.io/en/latest/userguide/datafiles.html).

The current package is a local prototype at version `0.1.0`. Its software is licensed under [MIT](../LICENSE), with the scope described in the [README](../README.md#license). The license file is included in the wheel and source archive. Building and testing the distribution does not publish it to GitHub or a package index.
