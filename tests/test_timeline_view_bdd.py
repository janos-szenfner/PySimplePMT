"""
pytest-bdd tests for the timeline frame (gantt_app/views/timeline_view.py).

Run with:
    python3 -m pytest tests/test_timeline_view_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/timeline_view.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()

pytestmark = pytest.mark.skipif(not HAVE_DISPLAY, reason='needs a display')


@pytest.fixture
def tctx():
    return SimpleNamespace(root=None, frame=None, reports=[])


@given('a Tk root for the timeline')
def timeline_root(tctx):
    tctx.root = ctk.CTk()
    tctx.root.withdraw()


@pytest.fixture(autouse=True)
def _teardown(tctx):
    yield
    if tctx.root is not None:
        try:
            for stray in list(tctx.root.winfo_children()):
                if isinstance(stray, ctk.CTkToplevel):
                    try:
                        stray.destroy()
                    except Exception:
                        pass
            tctx.root.destroy()
        except Exception:
            pass


def _project():
    from gantt_app.core.models import Project, Task
    project = Project(name='Timeline plan')
    project.add_task(Task(id='t1', name='Row', start_date=datetime(2026, 2, 2),
                          duration=3))
    return project


@when('a timeline frame is built')
def build_frame(tctx):
    from gantt_app.views.timeline_view import TimelineFrame
    tctx.reports = []
    project = _project()
    tctx.frame = TimelineFrame(
        tctx.root, get_project=lambda: project,
        on_style_changed=lambda sid: tctx.reports.append(sid))
    tctx.frame.pack()
    tctx.root.update_idletasks()


@when('a timeline frame is built with a bogus style')
def build_bogus(tctx):
    from gantt_app.views.timeline_view import TimelineFrame
    tctx.reports = []
    tctx.frame = TimelineFrame(tctx.root, get_project=_project(),
                               style_id='no-such-style')
    tctx.root.update_idletasks()


@when('a timeline frame is built with a plain project')
def build_plain(tctx):
    from gantt_app.views.timeline_view import TimelineFrame
    tctx.reports = []
    tctx.frame = TimelineFrame(tctx.root, get_project=_project())
    tctx.root.update_idletasks()


@then('the header and the canvas exist')
def check_built(tctx):
    assert tctx.frame.header is not None
    assert tctx.frame.canvas is not None
    assert tctx.frame.style_btn is not None


@then('the style is the default')
def check_default_style(tctx):
    from gantt_app.utils import boardrender
    assert tctx.frame.style_id == boardrender.DEFAULT_TIMELINE_STYLE


@then('the picker reads the style name')
def check_picker_label(tctx):
    text = tctx.frame.style_btn.cget('text')
    assert text.startswith('Style:'), text


@when('another style is chosen')
def choose_other(tctx):
    from gantt_app.utils import boardrender
    other = next(sid for sid in boardrender.timeline_style_ids()
                 if sid != tctx.frame.style_id)
    tctx.other = other
    tctx.frame.set_style(other)


@then('the picker reads the new name')
def check_new_name(tctx):
    assert tctx.frame.style_id == tctx.other


@then('the change is reported')
def check_reported(tctx):
    assert tctx.reports == [tctx.other], tctx.reports


@when('the current style is chosen again')
def choose_same(tctx):
    tctx.frame.set_style(tctx.frame.style_id)


@then('no change is reported')
def check_no_report(tctx):
    assert tctx.reports == [], tctx.reports


@when('a bogus style is chosen')
def choose_bogus(tctx):
    tctx.frame.set_style('no-such-style')


@when('the style picker is pressed')
def press_picker(tctx):
    tctx.frame._styles_menu()
    tctx.root.update_idletasks()


@then('a styles dropdown opens')
def check_dropdown(tctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    found = []
    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, CTkDropdownMenu):
                found.append(child)
            walk(child)
    walk(tctx.root)
    assert found, 'no styles dropdown'


@when('a project is set on it')
def set_project(tctx):
    tctx.frame.set_project(_project())
    tctx.root.update_idletasks()


@then('the frame holds together')
def check_holds(tctx):
    assert bool(tctx.frame.winfo_exists())


@when('the theme is reapplied')
def reapply_theme(tctx):
    tctx.frame.apply_theme()
    tctx.root.update_idletasks()


@when('a real size arrives')
def real_size(tctx):
    class Event:
        width = 400
        height = 300
    tctx.frame._on_configure(Event())
    tctx.root.update_idletasks()


@then('the redraw is scheduled or drawn')
def check_redraw(tctx):
    assert tctx.frame._last_size == (400, 300) or tctx.frame._redraw_pending


# ------------------------------------------------------------------
# the error guards
# ------------------------------------------------------------------

@when('a timeline frame is built with a broken reporter')
def build_broken_reporter(tctx):
    from gantt_app.views.timeline_view import TimelineFrame
    tctx.reports = []
    def boom(sid):
        raise RuntimeError('reporter fell over')
    tctx.frame = TimelineFrame(tctx.root, get_project=_project(),
                               on_style_changed=boom)
    tctx.root.update_idletasks()


@when('the drawing raises')
def drawing_raises(tctx, monkeypatch):
    from gantt_app.utils import boardrender
    def boom(*args, **kwargs):
        raise RuntimeError('drawing fell over')
    monkeypatch.setattr(boardrender, 'render_timeline', boom)
    tctx.frame._draw_content(400, 300)
