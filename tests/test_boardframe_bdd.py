"""
pytest-bdd tests for the board redraw mixin (gantt_app/views/boardframe.py),
driven through a real subclass - the timeline frame.

Run with:
    python3 -m pytest tests/test_boardframe_bdd.py -q
"""
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/boardframe.feature')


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
def bctx():
    return SimpleNamespace(root=None, frame=None, draws=[])


@given('a Tk root for the board mixin')
def board_root(bctx):
    bctx.root = ctk.CTk()
    bctx.root.withdraw()


@pytest.fixture(autouse=True)
def _teardown(bctx):
    yield
    if bctx.root is not None:
        try:
            bctx.root.destroy()
        except Exception:
            pass


@when('a timeline frame is built for it')
def build_frame(bctx, monkeypatch):
    from gantt_app.views.timeline_view import TimelineFrame
    from gantt_app.core.models import Project, Task
    project = Project(name='Board plan')
    project.add_task(Task(id='t1', name='Row',
                          start_date=datetime(2026, 2, 2), duration=2))
    bctx.draws = []
    frame = TimelineFrame(bctx.root, get_project=lambda: project)
    # count the draw handoffs rather than paint real content
    real_draw = frame._draw_content
    def counted(width, height):
        bctx.draws.append((width, height))
    frame._draw_content = counted
    bctx.frame = frame
    bctx.root.update_idletasks()


class _Size:
    def __init__(self, width, height):
        self.width = width
        self.height = height


@when('a big size is planted and refreshed')
def plant_big(bctx):
    bctx.frame._last_size = (800, 600)
    bctx.frame.refresh()
    bctx.root.update_idletasks()


@then('the content draw ran')
def check_drew(bctx):
    assert bctx.draws, 'no content draw happened'


@when('a tiny size is planted and refreshed')
def plant_tiny(bctx):
    bctx.frame._last_size = (50, 40)
    bctx.frame.refresh()
    bctx.root.update_idletasks()


@then('the content draw did not run')
def check_not_drew(bctx):
    assert bctx.draws == [], bctx.draws


@when('the same size arrives twice')
def size_twice(bctx):
    bctx.frame._last_size = (400, 300)
    bctx.frame._redraw_pending = False
    bctx.frame._on_configure(_Size(401, 301))   # a stray pixel: no redraw
    bctx.after_first = bctx.frame._redraw_pending


@then('only one redraw is pending at most')
def check_debounced(bctx):
    assert bctx.after_first is False


@when('two configures arrive before the idle')
def two_configures(bctx):
    bctx.frame._redraw_pending = False
    bctx.frame._last_size = (0, 0)
    bctx.frame._on_configure(_Size(400, 300))
    first = bctx.frame._redraw_pending
    bctx.frame._on_configure(_Size(420, 320))
    bctx.both = (first, bctx.frame._redraw_pending)


@then('the redraw stays pending once')
def check_pending_once(bctx):
    assert bctx.both == (True, True)


@when('a configure size is planted')
def plant_configure(bctx):
    bctx.frame._last_size = (640, 480)


@then('the size answers the planted size')
def check_size(bctx):
    # the unmapped canvas answers 1x1, so the fallback is the planted size
    assert bctx.frame._size() == (640, 480)


@when('the canvas is destroyed and redrawn')
def destroy_and_redraw(bctx):
    bctx.frame.canvas.destroy()
    try:
        bctx.frame._redraw_now()
        bctx.raised = False
    except Exception:
        bctx.raised = True


@then('nothing is drawn and nothing raises')
def check_noop(bctx):
    assert bctx.raised is False
    assert bctx.draws == []
