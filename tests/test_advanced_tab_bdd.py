"""
pytest-bdd tests for the Task Editor's Advanced tab (REQ-UI-040/041).

Run with:
    python3 -m pytest tests/test_advanced_tab_bdd.py -q

The model and chart-marker scenarios need no display; the ones that drive the
AdvancedTab widget build one and skip where there is none, as the rest of the
UI suites do.
"""
import tkinter as tk
from datetime import datetime, timedelta

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.core.models import Project, Task
from gantt_app.utils import chart_render as cr


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()

scenarios("features/advanced_tab.feature")

BASE = datetime(2026, 9, 1)


@pytest.fixture
def ctx():
    return {}


# ---------------------------------------------------------------------------
# Model - no display
# ---------------------------------------------------------------------------
@given("a new task", target_fixture="subject")
def a_new_task():
    return Task(show_in_timeline=True, id="1", name="New", start_date=BASE)


@given("a task with a deadline and a Must Finish On constraint",
       target_fixture="original")
def a_task_with_deadline_and_constraint():
    return Task(show_in_timeline=True, id="1", name="Build", start_date=BASE,
                end_date=BASE + timedelta(days=5),
                deadline=BASE + timedelta(days=7),
                constraint_type="MFO",
                constraint_date=BASE + timedelta(days=6))


@given("a task dict written before the Advanced tab existed",
       target_fixture="legacy")
def a_legacy_task_dict():
    data = Task(show_in_timeline=True, id="1", name="Old", start_date=BASE).to_dict()
    data.pop("deadline", None)
    data.pop("constraint_type", None)
    data.pop("constraint_date", None)
    return data


@given(parsers.parse('a task dict whose constraint is "{ctype}" but carries '
                     'a date'), target_fixture="legacy")
def a_dict_with_stray_date(ctype):
    data = Task(show_in_timeline=True, id="1", name="Stray", start_date=BASE).to_dict()
    data["constraint_type"] = ctype
    data["constraint_date"] = (BASE + timedelta(days=2)).isoformat()
    return data


@when("it is written to a dict and read back", target_fixture="subject")
def written_and_read_back(original):
    import json
    return Task.from_dict(json.loads(json.dumps(original.to_dict())))


@when("it is read back", target_fixture="subject")
def read_back(legacy):
    return Task.from_dict(legacy)


@then("its deadline is not set")
def deadline_not_set(subject):
    assert subject.deadline is None


@then(parsers.parse('its constraint type is "{ctype}"'))
def constraint_type_is(subject, ctype):
    assert subject.constraint_type == ctype


@then("its constraint date is not set")
def constraint_date_not_set(subject):
    assert subject.constraint_date is None


@then("the read-back deadline matches")
def reread_deadline_matches(original, subject):
    assert subject.deadline == original.deadline


@then(parsers.parse('the read-back constraint type is "{ctype}"'))
def reread_constraint_type(subject, ctype):
    assert subject.constraint_type == ctype


@then("the read-back constraint date matches")
def reread_constraint_date(original, subject):
    assert subject.constraint_date == original.constraint_date


# ---------------------------------------------------------------------------
# The AdvancedTab widget - needs a display
# ---------------------------------------------------------------------------
@given("an Advanced tab for a task", target_fixture="tab")
def an_advanced_tab(ctx):
    if not HAVE_DISPLAY:
        pytest.skip("needs a display")
    import customtkinter as ctk
    from gantt_app.views.advanced_tab import AdvancedTab

    root = ctk.CTk()
    root.withdraw()
    ctx["root"] = root
    task = Task(show_in_timeline=True, id="1", name="X", start_date=BASE,
                end_date=BASE + timedelta(days=3))
    tab = AdvancedTab(root, task)
    tab.update_idletasks()
    yield tab
    try:
        root.destroy()
    except tk.TclError:
        pass


def _state(tab):
    return str(tab.constraint_date_entry.entry.cget("state"))


@then("the constraint date box is disabled")
def constraint_date_disabled(tab):
    assert _state(tab) == tk.DISABLED


@then("the constraint date box is enabled")
def constraint_date_enabled(tab):
    assert _state(tab) == tk.NORMAL


@when(parsers.parse('the constraint type is set to "{title}"'))
def set_constraint_type(tab, title):
    tab.constraint_var.set(title)
    tab._on_constraint_changed()
    tab.update_idletasks()


@when("the constraint date is cleared")
def clear_constraint_date(tab):
    tab._clear(tab.constraint_date_entry)


@then("reading the tab is refused")
def reading_refused(tab):
    with pytest.raises(ValueError):
        tab.read_values()


@when("a deadline is picked")
def pick_deadline(tab):
    tab.deadline_entry.set_date(BASE + timedelta(days=10))


@when("the deadline is reset")
def reset_deadline(tab):
    tab._reset_deadline()


@then("the tab reports no deadline")
def tab_no_deadline(tab):
    assert tab.read_values()["deadline"] is None


# ---------------------------------------------------------------------------
# Task Type (Effort Behavior) and Effort-Driven - need a display
# ---------------------------------------------------------------------------
@given("an Advanced tab for a milestone", target_fixture="tab")
def an_advanced_tab_milestone(ctx):
    if not HAVE_DISPLAY:
        pytest.skip("needs a display")
    import customtkinter as ctk
    from gantt_app.views.advanced_tab import AdvancedTab

    root = ctk.CTk()
    root.withdraw()
    ctx["root"] = root
    task = Task(show_in_timeline=True, id="1", name="M", start_date=BASE, task_type="Milestone")
    tab = AdvancedTab(root, task)
    tab.update_idletasks()
    yield tab
    try:
        root.destroy()
    except tk.TclError:
        pass


@given("an Advanced tab for a summary task", target_fixture="tab")
def an_advanced_tab_summary(ctx):
    if not HAVE_DISPLAY:
        pytest.skip("needs a display")
    import customtkinter as ctk
    from gantt_app.views.advanced_tab import AdvancedTab

    root = ctk.CTk()
    root.withdraw()
    ctx["root"] = root
    task = Task(show_in_timeline=True, id="1", name="S", start_date=BASE,
                end_date=BASE + timedelta(days=3))
    tab = AdvancedTab(root, task, is_summary=True)
    tab.update_idletasks()
    yield tab
    try:
        root.destroy()
    except tk.TclError:
        pass


@when(parsers.parse('the task type is set to "{value}"'))
def set_task_type(tab, value):
    tab.effort_type_var.set(value)
    tab._on_effort_type_changed()
    tab.update_idletasks()


@then(parsers.parse('the task type is "{value}"'))
def task_type_is(tab, value):
    assert tab.effort_type_value() == value


@then(parsers.parse('reading the tab reports task type "{value}"'))
def read_reports_task_type(tab, value):
    assert tab.read_values()["effort_type"] == value


@then("effort-driven is on")
def effort_driven_on(tab):
    assert tab.effort_driven_var.get() is True


@then("effort-driven is off")
def effort_driven_off(tab):
    assert tab.effort_driven_var.get() is False


@then("the effort-driven checkbox is enabled")
def effort_driven_enabled(tab):
    assert str(tab.effort_driven_check.cget("state")) == tk.NORMAL


@then("the effort-driven checkbox is disabled")
def effort_driven_disabled(tab):
    assert str(tab.effort_driven_check.cget("state")) == tk.DISABLED


@then("the task type dropdown is disabled")
def task_type_disabled(tab):
    assert str(tab.effort_type_menu.cget("state")) == tk.DISABLED


# ---------------------------------------------------------------------------
# The Gantt markers - no display
# ---------------------------------------------------------------------------
def _one_task_layout(**task_kwargs):
    project = Project(name="Chart")
    project.add_task(Task(show_in_timeline=True, id="A", name="Anchor", start_date=BASE,
                          end_date=BASE + timedelta(days=1)))
    project.add_task(Task(show_in_timeline=True, id="T", name="Work", start_date=BASE,
                          end_date=BASE + timedelta(days=4), **task_kwargs))
    return cr.layout_chart(project, width=1200)


@given("a chart task finishing before its deadline", target_fixture="layout")
def task_before_deadline():
    return _one_task_layout(deadline=BASE + timedelta(days=10))


@given("a chart task finishing after its deadline", target_fixture="layout")
def task_after_deadline():
    return _one_task_layout(deadline=BASE + timedelta(days=1))


@given(parsers.parse('a chart task with a "{ctype}" constraint'),
       target_fixture="layout")
def task_with_constraint(ctype):
    return _one_task_layout(constraint_type=ctype,
                            constraint_date=BASE + timedelta(days=2))


def _markers(layout, kind):
    return [m for m in layout.markers if m["kind"] == kind]


@then("the deadline marker is green")
def deadline_green(layout):
    marks = _markers(layout, "deadline")
    assert marks
    assert marks[0]["color"] == cr.DEADLINE_ON_TRACK


@then("the deadline marker is red")
def deadline_red(layout):
    marks = _markers(layout, "deadline")
    assert marks
    assert marks[0]["color"] == cr.DEADLINE_SLIPPED


@then("the deadline marker has a dashed guide line")
def deadline_dashed(layout):
    assert _markers(layout, "deadline")[0]["dashed"] is True


@then("the bar is not marked slipped")
def bar_not_slipped(layout):
    work = next(b for b in layout.bars if b["task_id"] == "T")
    assert not work.get("slipped")


@then("the bar is marked slipped")
def bar_slipped(layout):
    work = next(b for b in layout.bars if b["task_id"] == "T")
    assert work.get("slipped")


@then("there is a red lock marker")
def red_lock(layout):
    marks = _markers(layout, "constraint_lock")
    assert marks
    assert marks[0]["color"] == cr.CONSTRAINT_RED


@then("there is a blue bracket marker")
def blue_bracket(layout):
    marks = _markers(layout, "constraint_bracket")
    assert marks
    assert marks[0]["color"] == cr.CONSTRAINT_BLUE


# ---------------------------------------------------------------------------
# Reload, mixed state and blur validation
# ---------------------------------------------------------------------------

def _dressed_task():
    return Task(show_in_timeline=True, id="9", name="Dressed", start_date=BASE,
                end_date=BASE + timedelta(days=4),
                deadline=BASE + timedelta(days=9),
                constraint_type="MSO",
                constraint_date=BASE + timedelta(days=2),
                effort_type="Fixed Duration",
                effort_driven=True,
                ignores_resource_calendars=True)


@when("values are reloaded from a dressed task")
def reload_dressed(tab):
    tab.set_values(_dressed_task())


@then("the deadline box shows the new deadline")
def deadline_box_shows(tab):
    assert tab.deadline_entry.get().strip() != ""


@then("the constraint dropdown shows the new constraint")
def constraint_shows_new(tab):
    from gantt_app.views.advanced_tab import CONSTRAINT_LABELS
    assert tab.constraint_var.get() == CONSTRAINT_LABELS["MSO"]


@when("values are reloaded from a bare task")
def reload_bare(tab):
    bare = Task(show_in_timeline=True, id="8", name="Bare", start_date=BASE)
    tab.set_values(bare)


@then("the deadline box is empty")
def deadline_box_empty(tab):
    assert tab.deadline_entry.get().strip() == ""


@then("the constraint dropdown shows the NA label")
def constraint_shows_na(tab):
    from gantt_app.views.advanced_tab import CONSTRAINT_LABELS
    assert tab.constraint_var.get() == CONSTRAINT_LABELS["NA"]


@when("the tab is marked mixed")
def mark_mixed_step(tab):
    tab.mark_mixed()


@then("the constraint dropdown shows the various label")
def constraint_shows_mixed(tab):
    from gantt_app.views.advanced_tab import MIXED_LABEL
    assert tab.constraint_var.get() == MIXED_LABEL


@when("a constraint is set and then reverted")
def set_and_revert(tab):
    from gantt_app.views.advanced_tab import CONSTRAINT_LABELS
    tab.constraint_var.set(CONSTRAINT_LABELS["MSO"])
    tab.constraint_date_entry.set_date(BASE + timedelta(days=2))
    tab.revert_to_na()


@then("the constraint date box is empty")
def constraint_date_empty(tab):
    assert tab.constraint_date_entry.get().strip() == ""


@when("the deadline box is blurred with an impossible date")
def blur_impossible(tab):
    entry = tab.deadline_entry
    tab._clear(entry)
    entry.entry.insert(0, "2026-02-30")
    tab._last_valid["deadline"] = "2026-09-05"
    tab._validate_on_blur(entry, "deadline")


@then("the box returns to the last good text")
def box_restored(tab):
    assert tab.deadline_entry.get().strip() == "2026-09-05"


@when("the deadline box is blurred with a good date")
def blur_good(tab):
    entry = tab.deadline_entry
    tab._clear(entry)
    entry.entry.insert(0, "2026-10-01")
    tab._validate_on_blur(entry, "deadline")


@then("the box keeps the good date")
def box_kept(tab):
    assert tab.deadline_entry.get().strip() == "2026-10-01"


@when("the deadline box is blurred empty")
def blur_empty(tab):
    entry = tab.deadline_entry
    tab._clear(entry)
    tab._validate_on_blur(entry, "deadline")


@then("no error is marked")
def no_error(tab):
    tip = getattr(tab.deadline_entry.entry, "tooltip_widget", None)
    assert tip is None or not getattr(tip, "text", "")


@then("painting a destroyed entry does not raise")
def paint_dead(tab):
    entry = tab.deadline_entry
    entry.entry.destroy()
    tab._paint(entry, enabled=False)
    tab._clear_error(entry)


# ---------------------------------------------------------------------------
# The conflict dialogs
# ---------------------------------------------------------------------------

def _conflict(with_preds=True):
    return {
        "constraint_type": "MFO",
        "constraint_date": BASE + timedelta(days=6),
        "reason": "predecessor",
        "predecessors": [(1, "Dig"), (2, "Pour")] if with_preds else [],
    }


@pytest.fixture
def conflict_ctx(ctx):
    if not HAVE_DISPLAY:
        pytest.skip("needs a display")
    import customtkinter as ctk
    root = ctk.CTk()
    root.withdraw()
    ctx["root"] = root
    yield ctx
    try:
        for stray in list(root.winfo_children()):
            try:
                stray.destroy()
            except tk.TclError:
                pass
        root.destroy()
    except tk.TclError:
        pass


@given("a conflict dialog with predecessors")
def conflict_dialog_preds(conflict_ctx):
    from gantt_app.views.advanced_tab import ConstraintConflictDialog
    conflict_ctx["dialog"] = ConstraintConflictDialog(
        conflict_ctx["root"], _conflict(with_preds=True))
    conflict_ctx["root"].update_idletasks()


@when("keep is pressed")
def press_keep(conflict_ctx):
    conflict_ctx["dialog"]._keep()


@then("the result is keep")
def result_keep(conflict_ctx):
    assert conflict_ctx["dialog"].result == "keep"


@when("remove is pressed")
def press_remove(conflict_ctx):
    conflict_ctx["dialog"]._remove()


@then("the result is remove")
def result_remove(conflict_ctx):
    assert conflict_ctx["dialog"].result == "remove"


@when("the dialog close is pressed")
def press_close(conflict_ctx):
    conflict_ctx["dialog"]._cancel()


@then("the result is cancel")
def result_cancel(conflict_ctx):
    assert conflict_ctx["dialog"].result == "cancel"


@given("a conflict dialog without predecessors")
def conflict_dialog_bare(conflict_ctx):
    from gantt_app.views.advanced_tab import ConstraintConflictDialog
    conflict_ctx["dialog"] = ConstraintConflictDialog(
        conflict_ctx["root"], _conflict(with_preds=False))
    conflict_ctx["root"].update_idletasks()


@then("it builds with no remove button")
def no_remove_button(conflict_ctx):
    import customtkinter as ctk
    buttons = []

    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                buttons.append(child)
            walk(child)
    walk(conflict_ctx["dialog"])
    labels = [b.cget("text") for b in buttons]
    assert "Remove Predecessors" not in labels
    assert "Keep Constraint" in labels


@when("ask is answered by a timer on the conflict dialog")
def conflict_ask_timed(conflict_ctx):
    from gantt_app.views.advanced_tab import ConstraintConflictDialog
    root = conflict_ctx["root"]
    # drop the fixture-built one; ask builds its own
    conflict_ctx["dialog"].destroy()

    def click_keep():
        for window in root.winfo_children():
            if isinstance(window, ConstraintConflictDialog):
                window._keep()
                return
    root.after(60, click_keep)
    conflict_ctx["answer"] = ConstraintConflictDialog.ask(
        root, _conflict(with_preds=True))
    root.update_idletasks()


@then("the conflict answer is keep")
def conflict_answer_keep(conflict_ctx):
    assert conflict_ctx["answer"] == "keep"


@given("an effort conflict dialog")
def effort_dialog(conflict_ctx):
    from gantt_app.core.effort import EditConflict
    from gantt_app.views.advanced_tab import EffortConflictDialog
    conflict = EditConflict(effort_type="Fixed Duration",
                            fixed="duration",
                            options=("work", "units"))
    conflict_ctx["dialog"] = EffortConflictDialog(conflict_ctx["root"], conflict)
    conflict_ctx["root"].update_idletasks()


@when("an effort variable is chosen")
def choose_effort_var(conflict_ctx):
    conflict_ctx["dialog"]._choose("work")


@then("the effort result is that variable")
def effort_result_var(conflict_ctx):
    assert conflict_ctx["dialog"].result == "work"


@when("the effort dialog is cancelled")
def cancel_effort(conflict_ctx):
    conflict_ctx["dialog"]._cancel()


@then("the effort result is None")
def effort_result_none(conflict_ctx):
    assert conflict_ctx["dialog"].result is None
