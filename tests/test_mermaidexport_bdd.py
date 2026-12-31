"""
pytest-bdd tests for the Mermaid export sheet
(gantt_app/views/mermaidexport.py).

Run with:
    python3 -m pytest tests/test_mermaidexport_bdd.py -q

Needs a display; skips where there is none. The save box and the
message boxes are faked - driving the real ones would end the test.
"""
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.core.models import Project, Task

scenarios('features/mermaidexport.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()


@pytest.fixture
def ctx(monkeypatch):
    """A root, a project, and the dialog kit with its boxes faked."""
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    import customtkinter as ctk

    ctx = SimpleNamespace(settings={}, infos=[], errors=[], asked=[],
                          browse_path=None, dialog=None)
    root = ctk.CTk()
    root.withdraw()
    ctx.root = root
    yield ctx
    if ctx.dialog is not None:
        try:
            ctx.dialog.destroy()
        except Exception:
            pass
    try:
        root.destroy()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def _fake_boxes(ctx, monkeypatch):
    from gantt_app.views import mermaidexport
    monkeypatch.setattr(mermaidexport.messagebox, 'showinfo',
                        lambda *a: ctx.infos.append(a))
    monkeypatch.setattr(mermaidexport.messagebox, 'showerror',
                        lambda *a: ctx.errors.append(a))

    def fake_saveas(**_kwargs):
        return ctx.browse_path

    monkeypatch.setattr(mermaidexport.filedialog, 'asksaveasfilename',
                        fake_saveas)


@given('a Tk root and a project')
def plain_project(ctx):
    ctx.project = Project(name='Plan')
    ctx.project.tasks = []


@given('a Tk root and a project with one task')
def one_task_project(ctx):
    ctx.project = Project(name='Plan')
    today = datetime(2026, 1, 5)
    ctx.project.tasks = [Task(id='t1', name='One', start_date=today,
                              end_date=today)]


@given(parsers.parse('a chart drawn at size {size:d} with the {theme} theme'))
def chart_settings(ctx, size, theme):
    ctx.chart = SimpleNamespace(
        chart_settings={'font_size': size, 'theme': theme})


@given(parsers.parse('a chart drawn with theme "{theme}"'))
def chart_theme(ctx, theme):
    ctx.chart = SimpleNamespace(chart_settings={'theme': theme})


def _open(ctx, chart=None):
    from gantt_app.views.mermaidexport import MermaidExportDialog
    ctx.dialog = MermaidExportDialog(ctx.root, ctx.project, chart)
    ctx.root.update_idletasks()


@when('the export sheet is opened')
def open_sheet(ctx):
    _open(ctx, getattr(ctx, 'chart', None))


@when('the export sheet is opened with no chart')
def open_sheet_bare(ctx):
    _open(ctx, None)


@then(parsers.parse('the size reads {size:d}'))
def check_size(ctx, size):
    assert ctx.dialog.size_var.get() == size


@then(parsers.parse('the theme reads "{theme}"'))
def check_theme(ctx, theme):
    assert ctx.dialog.theme_var.get() == theme


@when(parsers.parse('the size is set to {size:d}'))
def set_size(ctx, size):
    ctx.dialog.size_var.set(size)
    ctx.dialog._show_size()


@then(parsers.parse('the size label reads "{text}"'))
def check_size_label(ctx, text):
    assert ctx.dialog.size_label.cget('text') == text


@when('the destination is a real path')
def real_destination(ctx, tmp_path):
    ctx.dest = tmp_path / 'out.mmd'
    entry = ctx.dialog.path_entry
    entry.delete(0, tk.END)
    entry.insert(0, str(ctx.dest))


@when('the destination is an unwritable path')
def bad_destination(ctx):
    entry = ctx.dialog.path_entry
    entry.delete(0, tk.END)
    entry.insert(0, '/nonexistent-dir-xyz/deep/out.mmd')


@when('Export is pressed')
def press_export(ctx):
    ctx.dialog._export()


@then('the mermaid file exists')
def check_file(ctx):
    assert ctx.dest.exists()


@then('the success box was shown')
def check_success(ctx):
    assert ctx.infos


@then('the error box was shown')
def check_error(ctx):
    assert ctx.errors
