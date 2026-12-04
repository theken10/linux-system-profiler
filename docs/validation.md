# Validation

The project includes unit tests for alert threshold evaluation, procfs parsing, and JSON/CSV export behavior. The recorded development validation for this release was:

- `python -m unittest discover -s tests -v` — 7 tests passed.
- `PYTHONPATH=src python -m sysprof --count 1 --interval 0.2` — CLI smoke test completed.
- `python -m compileall -q src tests` — completed successfully.

Package installation with editable mode was not validated in the offline build environment because the configured build dependency could not be downloaded. Runtime code uses only the Python standard library.

Re-run the commands above on a Linux machine before relying on metrics from a production host.
