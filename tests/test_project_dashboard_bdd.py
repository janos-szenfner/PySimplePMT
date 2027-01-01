"""
pytest-bdd tests for the project dashboard frame
(gantt_app/views/project_dashboard.py).

Run with:
    python3 -m pytest tests/test_project_dashboard_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/project_dashboard.feature')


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
def dctx():
    return SimpleNamespace(root=None, frame=None, panels_saved=[])


@given('a Tk root for the dashboard')
def dash_root(dctx):
    dctx.root = ctk.CTk()
    dctx.root.withdraw()


@pytest.fixture(autouse=True)
def _teardown(dctx):
    yield
    if dctx.root is not None:
        try:
            for stray in list(dctx.root.winfo_children()):
                if isinstance(stray, ctk.CTkToplevel):
                    try:
                        stray.destroy()
                    except Exception:
                        pass
            dctx.root.destroy()
        except Exception:
            pass


def _project():
    from gantt_app.core.models import Project, Task
    project = Project(name='Dash plan')
    project.add_task(Task(id='t1', name='Row', start_date=datetime(2026, 2, 2),
                          duration=3))
    return project


def _build(dctx, panels=None, on_panels=None):
    from gantt_app.views.project_dashboard import ProjectDashboardFrame
    kwargs = {}
    if panels is not None:
        kwargs['enabled_ids'] = panels
    if on_panels is not None:
        kwargs['on_panels_changed'] = on_panels
    dctx.frame = ProjectDashboardFrame(dctx.root, get_project=_project(),
                                       **kwargs)
    dctx.frame.pack()
    dctx.root.update_idletasks()


@when('a dashboard frame is built')
def build_frame(dctx):
    from gantt_app.utils import boardrender
    dctx.panels_saved = []
    _build(dctx, panels=boardrender.all_panel_ids()[:2],
           on_panels=lambda panels: dctx.panels_saved.append(panels))


@when('a dashboard frame is built with four panels')
def build_four(dctx):
    from gantt_app.utils import boardrender
    four = boardrender.all_panel_ids()[:4]
    _build(dctx, panels=four)
    dctx.four = four


@when('a dashboard frame is built with one panel')
def build_one(dctx):
    from gantt_app.utils import boardrender
    one = boardrender.all_panel_ids()[:1]
    _build(dctx, panels=one)
    dctx.one = one


@when('a dashboard frame is built with a broken panels callback')
def build_broken_callback(dctx):
    def boom(panels):
        raise RuntimeError('save fell over')
    from gantt_app.utils import boardrender
    _build(dctx, panels=boardrender.all_panel_ids()[:2], on_panels=boom)


def _var(on):
    return ctk.BooleanVar(value=on)


@when('a panel is ticked on')
def tick_on(dctx):
    from gantt_app.utils import boardrender
    pid = next(p for p in boardrender.all_panel_ids()
               if p not in dctx.frame.enabled)
    dctx.ticked = pid
    dctx.frame._toggle_panel(pid, _var(True))
    dctx.root.update_idletasks()


@then('the panel joins the enabled list')
def check_joined(dctx):
    assert dctx.ticked in dctx.frame.enabled


@when('a fifth panel is ticked on')
def tick_fifth(dctx):
    from gantt_app.utils import boardrender
    # the cap is six and the registry holds five, so a full board is
    # manufactured: the refusal logic is what is pinned here
    dctx.frame.enabled = list(dctx.frame.enabled) + ['extra-5', 'extra-6']
    pid = next(p for p in boardrender.all_panel_ids()
               if p not in dctx.frame.enabled)
    dctx.fifth = pid
    dctx.fifth_var = _var(True)
    dctx.frame._toggle_panel(pid, dctx.fifth_var)
    dctx.root.update_idletasks()


@then('the fifth panel stays off')
def check_fifth_off(dctx):
    assert dctx.fifth not in dctx.frame.enabled
    assert dctx.fifth_var.get() is False


@then('the cap note shows')
def check_cap_note(dctx):
    text = dctx.frame.hint_label.cget('text')
    assert 'at most' in text, text


@when('that panel is ticked off')
def tick_last_off(dctx):
    pid = dctx.frame.enabled[0]
    dctx.last_var = _var(False)
    dctx.frame._toggle_panel(pid, dctx.last_var)
    dctx.root.update_idletasks()


@then('the panel stays on')
def check_stays_on(dctx):
    assert len(dctx.frame.enabled) == 1
    assert dctx.last_var.get() is True


@when('an enabled panel is ticked off')
def tick_off(dctx):
    assert len(dctx.frame.enabled) >= 2, 'need two panels to untick one'
    pid = dctx.frame.enabled[0]
    dctx.unticked = pid
    dctx.frame._toggle_panel(pid, _var(False))
    dctx.root.update_idletasks()


@when('a panel is ticked off')
def tick_any_off(dctx):
    pid = dctx.frame.enabled[0]
    dctx.unticked = pid
    dctx.frame._toggle_panel(pid, _var(False))
    dctx.root.update_idletasks()


@then('the panel leaves the enabled list')
def check_left(dctx):
    assert dctx.unticked not in dctx.frame.enabled


@then('the panels callback fires')
def check_callback(dctx):
    assert dctx.panels_saved, 'callback never fired'
    assert dctx.unticked not in dctx.panels_saved[-1]


@when('a panel is maximized')
def maximize(dctx):
    dctx.maxed = dctx.frame.enabled[0]
    dctx.frame.set_maximized(dctx.maxed)
    dctx.root.update_idletasks()


@then('the restore button shows')
def check_restore_shows(dctx):
    assert dctx.frame.maximized == dctx.maxed


@when('the grid is restored')
def restore_grid(dctx):
    dctx.frame.restore()
    dctx.root.update_idletasks()


@then('the restore button is hidden')
def check_restore_hidden(dctx):
    assert dctx.frame.maximized is None


@when('an unknown panel is maximized')
def maximize_unknown(dctx):
    dctx.frame.set_maximized('no-such-panel')
    dctx.root.update_idletasks()


@then('nothing is maximized')
def check_nothing_maximized(dctx):
    assert dctx.frame.maximized is None


@when('the same panel is maximized again')
def maximize_again(dctx):
    dctx.frame.set_maximized(dctx.maxed)
    dctx.root.update_idletasks()


@then('the panel is maximized')
def check_maximized(dctx):
    expected = getattr(dctx, 'maxed', None) or dctx.gpid
    assert dctx.frame.maximized == expected


@when('the panels button is pressed')
def press_panels(dctx):
    dctx.frame._panels_menu()
    dctx.root.update_idletasks()


@then('a panels dropdown opens')
def check_panels_dropdown(dctx):
    from gantt_app.views.toolbar import CTkDropdownMenu
    found = []
    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, CTkDropdownMenu):
                found.append(child)
            walk(child)
    walk(dctx.root)
    assert found, 'no panels dropdown'


@when('the cap note is shown')
def show_cap(dctx):
    dctx.frame._note_cap()
    dctx.root.update_idletasks()


@then('the hint mentions the cap')
def check_hint(dctx):
    assert 'at most' in dctx.frame.hint_label.cget('text')


@when('a project is set on the dashboard')
def set_project(dctx):
    dctx.frame.set_project(_project())
    dctx.root.update_idletasks()


@then('the dashboard holds together')
def check_holds(dctx):
    assert bool(dctx.frame.winfo_exists())


@when('escape is pressed')
def press_escape(dctx):
    dctx.frame._on_escape()


@then('the selection status answers')
def check_status(dctx):
    result = dctx.frame.selection_status()
    assert result is None or isinstance(result, str)


@when('the view is focused')
def focus_view(dctx):
    try:
        dctx.frame.focus_view()
        dctx.focus_error = False
    except Exception:
        dctx.focus_error = True
    assert not dctx.focus_error


# ------------------------------------------------------------------
# the wheel, hit-testing and clicks
# ------------------------------------------------------------------

class _PointEvent:
    def __init__(self, x=0, y=0, delta=0, num=0):
        self.x = x
        self.y = y
        self.delta = delta
        self.num = num


@when('the wheel turns with the scrollbar up')
def wheel_with_scrollbar(dctx, monkeypatch):
    monkeypatch.setattr(dctx.frame._hscroll, 'winfo_ismapped', lambda: True)
    dctx.frame._on_wheel(_PointEvent(delta=-120))
    dctx.root.update_idletasks()


@then('the canvas is scrolled or steady')
def check_scrolled(dctx):
    assert bool(dctx.frame.winfo_exists())


@when('the wheel turns with no scrollbar')
def wheel_no_scrollbar(dctx):
    dctx.frame._on_wheel(_PointEvent(delta=-120))
    dctx.root.update_idletasks()


@when('the view reports its span')
def report_span(dctx):
    dctx.frame._on_xscroll('0.0', '0.5')
    dctx.root.update_idletasks()


def _identity_canvas(dctx):
    # an unmapped canvas answers canvasx/canvasy unconverted; the hit tests
    # are about the rectangles, not the scroll conversion
    dctx.frame.canvas.canvasx = lambda x: x
    dctx.frame.canvas.canvasy = lambda y: y


@when('a glyph rectangle is planted')
def plant_glyph(dctx):
    pid = dctx.frame.enabled[0]
    dctx.gpid = pid
    _identity_canvas(dctx)
    dctx.frame._glyph_rects[pid] = (10, 10, 30, 30)


@when('the pointer moves over it')
def pointer_over(dctx):
    dctx.frame._on_motion(_PointEvent(x=20, y=20))
    dctx.root.update_idletasks()


@then('the cursor is a hand')
def check_hand(dctx):
    assert dctx.frame.canvas.cget('cursor') == 'hand2'


@when('the pointer moves elsewhere')
def pointer_elsewhere(dctx):
    dctx.frame._on_motion(_PointEvent(x=200, y=200))
    dctx.root.update_idletasks()


@then('the cursor is plain')
def check_plain(dctx):
    assert dctx.frame.canvas.cget('cursor') in ('', 'none')


@when('a panel rectangle is planted')
def plant_panel(dctx):
    pid = dctx.frame.enabled[0]
    dctx.gpid = pid
    _identity_canvas(dctx)
    dctx.frame._panel_rects[pid] = (10, 10, 100, 100)
    dctx.frame._glyph_rects[pid] = (80, 10, 95, 25)


@then('the panel is found at its centre')
def check_panel_found(dctx):
    assert dctx.frame._panel_at(50, 50) == dctx.gpid
    assert dctx.frame._panel_at(500, 500) is None


@then('the glyph is found at its centre')
def check_glyph_found(dctx):
    assert dctx.frame._glyph_at(87, 17) == dctx.gpid
    assert dctx.frame._glyph_at(500, 500) is None


@when('the glyph is clicked')
def click_glyph(dctx):
    dctx.frame._on_click(_PointEvent(x=20, y=20))
    dctx.root.update_idletasks()


@when('the panel is double-clicked')
def double_click_panel(dctx):
    dctx.frame._on_double_click(_PointEvent(x=50, y=50))
    dctx.root.update_idletasks()


@when('empty space is double-clicked')
def double_click_empty(dctx):
    dctx.frame._panel_rects.clear()
    dctx.frame._on_double_click(_PointEvent(x=500, y=500))
    dctx.root.update_idletasks()


# ------------------------------------------------------------------
# constructor fallback, draw failure, escape-restore
# ------------------------------------------------------------------

@when('a dashboard frame is built with no panels')
def build_no_panels(dctx):
    _build(dctx, panels=[])


@then('every panel is enabled')
def check_all_enabled(dctx):
    from gantt_app.utils import boardrender
    assert dctx.frame.enabled == boardrender.all_panel_ids()


@when('the renderer raises on the next draw')
def renderer_raises(dctx, monkeypatch):
    from gantt_app.utils import boardrender
    def boom(*args, **kwargs):
        raise RuntimeError('draw fell over')
    monkeypatch.setattr(boardrender, 'render_dashboard', boom)
    dctx.frame._panel_rects['x'] = (0, 0, 1, 1)
    try:
        dctx.frame._draw_content(400, 300)
    except RuntimeError:
        pass


@then('the hit-test rectangles are cleared')
def check_rects_cleared(dctx):
    assert dctx.frame._panel_rects == {}
    assert dctx.frame._glyph_rects == {}
