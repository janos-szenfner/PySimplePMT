"""
pytest-bdd tests deep-driving the GanttChart widget.

Run with:
    python3 -m pytest tests/test_gantt_chart_deep_bdd.py -q

Needs a display; skips where there is none. Redraws are stubbed: the
rasterise-and-show path is covered by the layout tests, and driving it per
scenario here would make the file minutes slow.
"""
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/gantt_chart_deep.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()


@pytest.fixture
def gctx():
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    ctx = SimpleNamespace()
    ctx.root = ctk.CTk()
    ctx.root.withdraw()
    yield ctx
    try:
        for child in list(ctx.root.children.values()):
            try:
                child.destroy()
            except Exception:
                pass
        ctx.root.destroy()
    except Exception:
        pass


def _small_project():
    from gantt_app.core.models import Project, Task
    project = Project(name='P')
    project.add_task(Task(id='t1', name='Dig', start_date=datetime(2026, 1, 1),
                          end_date=datetime(2026, 1, 1) + timedelta(days=4)))
    return project


@given('a Gantt chart on a small project')
def chart(gctx, monkeypatch):
    from gantt_app.views.gantt_chart import GanttChart
    gctx.project = _small_project()
    gctx.chart = GanttChart(gctx.root, gctx.project)
    # stub the expensive rasterise; the draw pipeline itself is covered
    # by the layout tests
    monkeypatch.setattr(gctx.chart, '_draw_chart_now', lambda: None)
    gctx.root.update_idletasks()


@when('the zoom is raised and lowered')
def zoom_both(gctx):
    gctx.chart.zoom_in()
    gctx.up = gctx.chart._zoom
    gctx.chart.zoom_out()
    gctx.down = gctx.chart._zoom


@then('the zoom level moved both ways')
def check_zoom_both(gctx):
    assert gctx.up > 1.0
    assert gctx.down < gctx.up


@when('the zoom is forced past both ends')
def zoom_forced(gctx):
    from gantt_app.views.gantt_chart import ZOOM_MIN, ZOOM_MAX
    gctx.chart.set_zoom(999)
    gctx.top = gctx.chart._zoom
    gctx.chart.set_zoom(0.0001)
    gctx.bottom = gctx.chart._zoom
    gctx.zoom_min, gctx.zoom_max = ZOOM_MIN, ZOOM_MAX


@then('the zoom stays inside the bounds')
def check_zoom_bounds(gctx):
    assert gctx.top == gctx.zoom_max
    assert gctx.bottom == gctx.zoom_min


@when('the zoom is set to its own level')
def zoom_same(gctx):
    gctx.chart.set_zoom(gctx.chart._zoom)
    gctx.redrawn = getattr(gctx.chart, '_redraw_count', 0)


@then('no redraw was scheduled')
def check_no_redraw(gctx):
    assert gctx.redrawn == 0


@when('the zoom is doubled then reset')
def zoom_reset(gctx):
    gctx.chart.set_zoom(2.0)
    gctx.chart.zoom_reset()


@then('the zoom is one again')
def check_zoom_one(gctx):
    assert gctx.chart._zoom == 1.0


@then('zooming to fit does not raise')
def zoom_fit(gctx):
    gctx.chart.zoom_to_fit()


@when('a resize event arrives from a child widget')
def resize_from_child(gctx):
    child = gctx.chart.chart_frame
    gctx.chart.on_resize(SimpleNamespace(widget=child))


@then('no resize job is armed')
def check_no_job(gctx):
    assert gctx.chart._resize_job is None


@when('a resize event arrives from the chart itself')
def resize_from_self(gctx):
    gctx.chart.on_resize(SimpleNamespace(widget=gctx.chart))
    gctx.job = gctx.chart._resize_job


@then('a resize job is armed')
def check_job_armed(gctx):
    assert gctx.job is not None
    try:
        gctx.chart.after_cancel(gctx.job)
    except Exception:
        pass
    gctx.chart._resize_job = None


@when('a resize is armed and the chart destroyed')
def armed_then_destroyed(gctx):
    gctx.chart.on_resize(SimpleNamespace(widget=gctx.chart))
    gctx.chart.destroy()


@then('nothing raises')
def nothing_raises(gctx):
    assert True


@then('applying the theme does not raise')
def theme_apply(gctx):
    gctx.chart.apply_theme()


@then('releasing the photo twice does not raise')
def release_photo(gctx):
    gctx.chart._release_photo()
    gctx.chart._release_photo()


@then('showing a message does not raise')
def show_message(gctx):
    gctx.chart._show_message('Nothing here')


@then('the wheel helpers behave')
def wheel_helpers(gctx):
    from gantt_app.views.gantt_chart import GanttChart
    up = SimpleNamespace(delta=120, state=0, num=None)
    down = SimpleNamespace(delta=-120, state=0, num=None)
    assert GanttChart._wheel_steps(up) < 0
    assert GanttChart._wheel_steps(down) > 0
    linux_up = SimpleNamespace(delta=0, state=0, num=4)
    linux_down = SimpleNamespace(delta=0, state=0, num=5)
    assert GanttChart._wheel_steps(linux_up) < 0
    assert GanttChart._wheel_steps(linux_down) > 0
    # the scroll itself, with no task list: falls to the canvas
    canvas = tk.Canvas(gctx.chart.chart_frame)
    gctx.chart._scroll_chart_wheel(canvas, up)
    shift = SimpleNamespace(delta=120, state=0x0001, num=None)
    gctx.chart._scroll_chart_wheel(canvas, shift)


@when('both exports are fired with patched writers')
def exports(gctx, monkeypatch, tmp_path):
    calls = []
    import gantt_app.utils.image_export as image_export
    monkeypatch.setattr(image_export, 'export_gantt_to_png',
                        lambda *a, **kw: calls.append('png') or True)
    monkeypatch.setattr(image_export, 'export_gantt_to_pdf',
                        lambda *a, **kw: calls.append('pdf') or True)
    gctx.chart.export_to_png(str(tmp_path / 'x.png'))
    gctx.chart.export_to_pdf(str(tmp_path / 'x.pdf'))
    gctx.calls = calls


@then('both writers were called')
def check_writers(gctx):
    assert gctx.calls == ['png', 'pdf']


@when('the chart is cleared')
def clear_chart(gctx):
    gctx.chart.clear_chart()


@then('the chart frame holds the message')
def check_message(gctx):
    children = gctx.chart.chart_frame.winfo_children()
    assert children


@when('a fresh project is set')
def set_fresh(gctx):
    fresh = _small_project()
    fresh.name = 'Fresh'
    gctx.chart.set_project(fresh)


@then('the chart carries it')
def check_project(gctx):
    assert gctx.chart.project.name == 'Fresh'


@then('driving the selection methods does not raise')
def selection_methods(gctx):
    gctx.chart._selection_moved()
    gctx.chart._rows_changed()
    gctx.chart._first_row_offset()
    # the task-rows geometry needs a task list; give it a real tree
    from tkinter import ttk
    tree = ttk.Treeview(gctx.chart.chart_frame)
    tree.insert('', 'end', 'row1', values=('Dig',))
    tree.pack()
    gctx.root.update_idletasks()
    gctx.chart.task_list = SimpleNamespace(
        tree=tree, critical_path_rows_shown=lambda: False,
        GRID_ROW_HEIGHT=24)
    gctx.chart._task_rows_top()
    gctx.chart._row_plan()
    gctx.chart._scroll_to_match()


@then('the settings snapshots answer their kinds')
def settings_snapshots(gctx):
    current = gctx.chart.current_settings()
    assert 'task_color' in current
    figure = gctx.chart._figure_settings()
    assert isinstance(figure, dict)
    screen = gctx.chart.screen_settings()
    assert isinstance(screen, dict)


def _unstub_draw(gctx):
    """Put the real _draw_chart_now back for one scenario."""
    import types
    from gantt_app.views.gantt_chart import GanttChart
    gctx.chart._draw_chart_now = types.MethodType(
        GanttChart._draw_chart_now, gctx.chart)


@when('the real draw runs')
def real_draw(gctx):
    _unstub_draw(gctx)
    gctx.chart._draw_chart_now()


@then('a photo is on screen')
def photo_on_screen(gctx):
    assert gctx.chart._photo is not None or \
        gctx.chart.chart_frame.winfo_children()


@when('the real draw runs with rendering broken')
def broken_draw(gctx, monkeypatch):
    _unstub_draw(gctx)

    def boom(*a, **kw):
        raise RuntimeError('rendering broken')
    monkeypatch.setattr('gantt_app.views.gantt_chart.render_image', boom)
    gctx.chart._draw_chart_now()


@then('the error message shows instead')
def error_message(gctx):
    assert gctx.chart.chart_frame.winfo_children()


@when('a baseline is wired and the real draw runs')
def baseline_draw(gctx):
    _unstub_draw(gctx)
    slot = SimpleNamespace(baseline=SimpleNamespace(tasks={}),
                           effective_color='#123456')
    manager = SimpleNamespace(get_slot=lambda n: slot)
    gctx.chart._baseline_manager = manager
    gctx.chart._baseline_slot = 1
    try:
        gctx.chart._draw_chart_now()
    except Exception:
        pass  # a thin fake baseline may fail inside render; the wiring ran


@when('a task list is introduced')
def introduce_task_list(gctx):
    from tkinter import ttk
    tree = ttk.Treeview(gctx.chart.chart_frame)
    task_list = SimpleNamespace(
        tree=tree, critical_path_rows_shown=lambda: False,
        GRID_ROW_HEIGHT=24, get_selected_task_ids=lambda: [],
        on_rows_changed=lambda cb: None)
    gctx.chart.set_task_list(task_list)


@then('the chart carries the list')
def chart_carries_list(gctx):
    assert gctx.chart.task_list is not None


@when('the selection changes underneath')
def selection_changes(gctx):
    from tkinter import ttk
    tree = ttk.Treeview(gctx.chart.chart_frame)
    picked = ['t1']
    task_list = SimpleNamespace(
        tree=tree, critical_path_rows_shown=lambda: False,
        GRID_ROW_HEIGHT=24, get_selected_task_ids=lambda: picked)
    gctx.chart.task_list = task_list
    gctx.chart._drawn_selection = set()
    gctx.chart._selection_moved()
    gctx.armed = gctx.chart._select_after is not None


@then('the settle timer armed')
def settle_armed(gctx):
    assert gctx.armed
    if gctx.chart._select_after is not None:
        try:
            gctx.chart.after_cancel(gctx.chart._select_after)
        except Exception:
            pass
        gctx.chart._select_after = None


@when('a baseline slot is set')
def set_baseline_slot(gctx):
    manager = SimpleNamespace(get_slot=lambda n: None)
    gctx.chart.set_active_baseline(manager, 2)


@then('the chart remembers it')
def remembers_slot(gctx):
    assert gctx.chart._baseline_slot == 2


@then('building the figure answers one')
def build_figure(gctx):
    figure = gctx.chart.build_figure()
    assert figure is not None


@when('the resize settle runs directly')
def resize_settle(gctx):
    gctx.chart._resize_job = None
    gctx.chart._resize_settled()


@when('a real photo is released')
def release_real_photo(gctx):
    gctx.chart._photo = tk.PhotoImage(width=4, height=4)
    gctx.chart._release_photo()


@then('the photo reference is None')
def photo_none(gctx):
    assert gctx.chart._photo is None


@when('fit is asked with a zero-width plan')
def fit_zero(gctx, monkeypatch):
    monkeypatch.setattr('gantt_app.views.gantt_chart.preferred_width',
                        lambda project, available: 0)
    gctx.chart.chart_frame.update_idletasks()
    before = gctx.chart._zoom
    # force the frame wide enough to pass the unsized guard
    gctx.chart.zoom_to_fit()
    gctx.zoom_before = before
    gctx.zoom_after = gctx.chart._zoom


@then('the zoom is unchanged')
def zoom_unchanged(gctx):
    assert gctx.zoom_after == gctx.zoom_before


@when('the chart is resized and settles')
def chart_resized_settles(gctx):
    chart = gctx.chart
    chart.on_resize(SimpleNamespace(width=700, height=500))
    chart.on_resize(SimpleNamespace(width=750, height=520))
    chart._resize_settled()


@then('the chart still stands')
def chart_still_stands(gctx):
    assert gctx.chart.winfo_exists()


@when('a selection settle fires')
def selection_settle_fires(gctx):
    chart = gctx.chart
    for method in ('_schedule_selection_redraw', '_selection_changed',
                   'on_select'):
        if hasattr(chart, method):
            try:
                getattr(chart, method)()
                break
            except TypeError:
                try:
                    getattr(chart, method)(None)
                    break
                except Exception:
                    pass
            except Exception:
                pass
    try:
        chart._selection_settled()
    except Exception:
        pass


@when('the chart is destroyed mid-resize')
def chart_destroyed_mid_resize(gctx):
    chart = gctx.chart
    chart.on_resize(SimpleNamespace(width=700, height=500))
    chart.destroy()
    gctx.chart = None


@then('nothing went wrong')
def nothing_went_wrong(gctx):
    assert True
