"""
pytest-bdd tests for the export functions' success and failure paths
(gantt_app/utils/image_export.py).

Run with:
    python3 -m pytest tests/test_image_export_bdd.py -q

The files' contents are pinned in test_boards.py and pdf_pages.feature;
what is pinned here is that every exporter answers honestly when the
write cannot happen. Nothing needs a display.
"""
from datetime import datetime
from types import SimpleNamespace

import pytest
from pytest_bdd import given, scenarios, then, when

from gantt_app.core.models import Project, Task

scenarios('features/image_export.feature')

IMPOSSIBLE = '/proc/definitely-not-writable/export.out'


@pytest.fixture
def ctx():
    return SimpleNamespace(project=None, result=None, path=None)


@given('a one-task project to export')
def one_task(ctx):
    today = datetime(2026, 1, 5)
    ctx.project = Project(name='Plan')
    ctx.project.tasks = [Task(id='t1', name='One', start_date=today,
                              end_date=today)]


def _export(ctx, kind, destination):
    from gantt_app.utils import image_export
    func = {
        'chart PNG': image_export.export_gantt_to_png,
        'chart PDF': image_export.export_gantt_to_pdf,
        'chart SVG': image_export.export_gantt_to_svg,
        'chart HTML': image_export.export_gantt_to_html,
        'dashboard PNG': image_export.export_dashboard_to_png,
        'dashboard PDF': image_export.export_dashboard_to_pdf,
        'timeline PNG': image_export.export_timeline_to_png,
        'timeline PDF': image_export.export_timeline_to_pdf,
    }[kind]
    ctx.result = func(ctx.project, str(destination))


@when('the chart is exported to PNG in a temporary directory')
def png_ok(ctx, tmp_path):
    ctx.path = tmp_path / 'chart.png'
    _export(ctx, 'chart PNG', ctx.path)


@when('the dashboard is exported to PNG in a temporary directory')
def dashboard_png_ok(ctx, tmp_path):
    ctx.path = tmp_path / 'dash.png'
    _export(ctx, 'dashboard PNG', ctx.path)


@when('the chart is exported to PNG at an impossible path')
def png_bad(ctx):
    _export(ctx, 'chart PNG', IMPOSSIBLE)


@when('the chart is exported to PDF at an impossible path')
def pdf_bad(ctx):
    _export(ctx, 'chart PDF', IMPOSSIBLE)


@when('the chart is exported to SVG at an impossible path')
def svg_bad(ctx):
    _export(ctx, 'chart SVG', IMPOSSIBLE)


@when('the chart is exported to HTML at an impossible path')
def html_bad(ctx):
    _export(ctx, 'chart HTML', IMPOSSIBLE)


@when('the dashboard is exported to PNG at an impossible path')
def dash_png_bad(ctx):
    _export(ctx, 'dashboard PNG', IMPOSSIBLE)


@when('the dashboard is exported to PDF at an impossible path')
def dash_pdf_bad(ctx):
    _export(ctx, 'dashboard PDF', IMPOSSIBLE)


@when('the timeline is exported to PNG at an impossible path')
def tl_png_bad(ctx):
    _export(ctx, 'timeline PNG', IMPOSSIBLE)


@when('the timeline is exported to PDF at an impossible path')
def tl_pdf_bad(ctx):
    _export(ctx, 'timeline PDF', IMPOSSIBLE)


@then('the export reports success')
def success(ctx):
    assert ctx.result is True


@then('the export reports failure')
def failure(ctx):
    assert ctx.result is False


@then('the file exists')
def exists(ctx):
    assert ctx.path.exists() and ctx.path.stat().st_size > 0
