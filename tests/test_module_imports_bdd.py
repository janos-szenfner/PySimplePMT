"""
pytest-bdd smoke tests: every production module imports cleanly.

Run with:
    python3 -m pytest tests/test_module_imports_bdd.py -q

A broken import in a module no test happens to load ships broken - the
v1.72.8 export pipeline was exactly that. Importing is all these
scenarios do: the modules guard their optional dependencies into
functions already, so a module-level import must always succeed.
Nothing here needs a display.
"""
import importlib
import pkgutil
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

import gantt_app

scenarios('features/module_imports.feature')


@pytest.fixture
def ctx():
    return SimpleNamespace(imported=[], failures=[])


def _walk(ctx, package_name):
    """Import every module under the named subpackage, or the whole app."""
    if package_name:
        root = importlib.import_module(f'gantt_app.{package_name}')
        prefixes = [f'gantt_app.{package_name}.']
        paths = [root.__path__]
    else:
        prefixes = ['gantt_app.']
        paths = [gantt_app.__path__]

    for path in paths:
        for info in pkgutil.walk_packages(path, prefixes[0]):
            name = info.name
            try:
                importlib.import_module(name)
                ctx.imported.append(name)
            except Exception as exc:  # noqa: BLE001 - report, don't stop
                ctx.failures.append(f'{name}: {exc}')


@when(parsers.parse('the "{package}" package is walked and imported'))
def walk_subpackage(ctx, package):
    _walk(ctx, package)


@when('the whole package is walked and imported')
def walk_all(ctx):
    _walk(ctx, None)


@then('every module imported without error')
def check_no_failures(ctx):
    assert ctx.failures == [], \
        f'{len(ctx.failures)} module(s) failed to import:\n' + \
        '\n'.join(ctx.failures)


@then('the walk found some modules')
def check_some(ctx):
    assert ctx.imported, 'the walk imported nothing - it is not walking'


@then('the walk reached at least 80 modules')
def check_coverage_count(ctx):
    assert len(ctx.imported) >= 80, (
        f'only {len(ctx.imported)} modules imported - the walk is not '
        f'reaching the whole package')
