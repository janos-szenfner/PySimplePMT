"""
3-Panel Resource Planning Matrix.

A single-screen resource view that sits beside the standard WBS / Gantt
viewport and is toggled from the bottom status bar.  It shows the plan's
task list with the assignment facts in its columns, the resource pool
with capacity indicators, and a weekly stacking heatmap.  There was an
inspector panel between the first two; its fields moved into the task
list's columns and its two buttons under the list, which is all the
panel was doing (issue #126).

This first version uses selection + buttons for assignment and a Tk canvas
for the heatmap.  Full drag-and-drop and a plotly renderer can be layered on
later without changing the public shape of the class.
"""

import copy
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import ttk
from typing import Callable, Dict, List, Optional, Set, Tuple

import customtkinter as ctk

from gantt_app.views import theme
from gantt_app.core.models import Project, Task
from gantt_app.core.resource_model import (
    CostResource, Resource, ResourceRepository, ResourceType, TeamPool,
)
from gantt_app.utils.log import get_logger
from gantt_app.views.assigntask import _status_badge
from gantt_app.views.scrollframe import ScrollFrame
from gantt_app.views.resource_usage import ResourceUsageGrid
from gantt_app.views.statusline import entity_status_line, task_status_line

logger = get_logger(__name__)


RESOURCE_BOARD_TREEVIEW_STYLE = 'ResourceBoard.Treeview'
MOUSEWHEEL_SEQUENCE = '<MouseWheel>'
BUTTON4_SEQUENCE = '<Button-4>'
BUTTON5_SEQUENCE = '<Button-5>'
ALL_TYPES_LABEL = 'All Types'

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DAY_LABELS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

STATUS_UNASSIGNED = "Status: Unassigned"


def _entity_by_id(repo: ResourceRepository, entity_id: str):
    return (repo.resources.get(entity_id) or repo.teams.get(entity_id)
            or repo.costs.get(entity_id))


def _cost_committed(entity_id: str, project: Project) -> float:
    """Every assignment of a cost resource across the plan, summed."""
    return sum(
        float(assignment.get("cost", 0.0) or 0.0)
        for task in project.tasks
        for assignment in task.resource_assignments
        if assignment.get("resource_id") == entity_id)


def _working_days_between(start: date, end: date) -> int:
    if not start or not end or end < start:
        return 0
    days = 0
    current = start
    while current <= end:
        days += 1
        current += timedelta(days=1)
    return days


def _daily_task_load(entity_id: str, project: Project) -> Dict[date, float]:
    """Spread an entity's task assignments over their working days."""
    load: Dict[date, float] = {}
    for task in project.tasks:
        if task.is_milestone:
            continue
        for assignment in task.resource_assignments:
            if assignment.get("resource_id") != entity_id:
                continue
            _spread_assignment_load(load, task, assignment, project)
    return load


def _spread_assignment_load(load: Dict[date, float], task, assignment,
                            project: Project) -> None:
    """Spread one assignment's effort across the task's working days."""
    estimated = float(assignment.get("estimated_hours", 0.0))
    split = float(assignment.get("resource_split", 100.0)) / 100.0
    effort = estimated * split
    start = task.start_date
    end = task.end_date or start
    if effort <= 0 or not start or not end:
        return

    workdays = _assignment_workdays(task, start, end, project)
    if not workdays:
        return
    per_day = effort / len(workdays)
    for day in workdays:
        load[day] = load.get(day, 0.0) + per_day


def _assignment_workdays(task, start, end, project: Project) -> List[date]:
    """The working dates spanned by one assignment."""
    calendar = project.calendar_for(task)
    raw_workdays = [
        start + timedelta(days=i)
        for i in range((end - start).days + 1)
    ]
    return [
        (d.date() if isinstance(d, datetime) else d)
        for d in raw_workdays
        if calendar.is_working_day(d)
    ]


def _daily_load_for_resource(
    resource: Resource,
    project: Project,
) -> Dict[date, float]:
    return _daily_task_load(resource.id, project)


def _team_load_for_date(
    team: TeamPool,
    resources: List[Resource],
    project: Project,
) -> Dict[date, float]:
    """Aggregate direct team assignments and member load on each date."""
    load = _daily_task_load(team.id, project)
    for resource in resources:
        if team.id not in resource.team_memberships:
            continue
        ratio = resource.team_memberships[team.id]
        for day, hours in _daily_load_for_resource(resource, project).items():
            if ratio > 0 and hours > 0:
                load[day] = load.get(day, 0.0) + hours * ratio
    return load


class ResourceBoard(ctk.CTkFrame):
    """
    The 3-panel resource planning view.

    PARAMETERS:
    -----------
    parent : ctk.CTkFrame
        The viewport frame that will hold this view.
    project : Project
        The active project.
    on_status : Callable[[str], None]
        Optional callback to mirror status messages to the footer.
    on_project_changed : Callable[[], None]
        Optional callback fired when an assign or de-assign has changed the
        project, so the rest of the view can reschedule and redraw.
    project_tracker :
        Optional undo tracker; assignment changes go through it when given.
    """

    def __init__(
        self,
        parent,
        project: Project,
        on_status: Optional[Callable[[str], None]] = None,
        on_project_changed: Optional[Callable[[], None]] = None,
        project_tracker=None,
    ) -> None:
        super().__init__(parent)
        self.project = project
        self.on_status = on_status
        self.on_project_changed = on_project_changed
        self.project_tracker = project_tracker

        self._selected_task_id: Optional[str] = None
        self._selected_resource_id: Optional[str] = None
        #: ('task', id) or ('entity', id) - whichever was clicked last, so
        #: the status bar describes the latest pick, not an older one.
        self._status_subject: Optional[Tuple[str, str]] = None
        #: The task rows the reader folded away. Branches open by
        #: default - hiding indented rows behind a collapsed parent is
        #: the surprise issue #124 reports - so what is remembered is
        #: which rows the reader closed, not which they opened.
        self._closed_task_ids: Set[str] = set()
        self._drag_task_id: Optional[str] = None
        self._drag_origin: Optional[Tuple[int, int]] = None
        self._drag_window: Optional[tk.Toplevel] = None

        # The three panels sit in a draggable paned window, the same as
        # the task list and the Gantt chart split, so the reader can
        # widen one at another's expense. The default split - task list
        # 2, pool 1, heatmap 4 - is kept until the reader drags a
        # divider; see _keep_default_proportions. (There were four
        # panels until issue #126 folded the inspector into the task
        # list.)
        self._pane_weights = (2, 1, 4)
        self._panels: List[ctk.CTkFrame] = []
        self._user_sized = False
        self._heatmap_reset_pending = True

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._panes = ttk.PanedWindow(
            self, orient=tk.HORIZONTAL, style='Gantt.TPanedwindow')
        self._panes.grid(row=0, column=0, sticky="nsew")

        #: The board's second face: the usage grid shares the paned
        #: window's cell, and set_mode lifts whichever one the ribbon's
        #: toggle names. Both stay built so a swap costs a lift, not a
        #: rebuild, and the sashes keep the reader's split.
        self._usage_grid = ResourceUsageGrid(
            self, project, on_status=on_status,
            on_project_changed=on_project_changed,
            project_tracker=project_tracker)
        self._usage_grid.grid(row=0, column=0, sticky="nsew")
        self._mode = 'matrix'
        self._panes.lift()

        self._build_task_list_panel()
        self._build_pool_panel()
        self._build_heatmap_panel()

        # A press that lands on the paned window itself is on a divider - a
        # press inside a panel goes to that panel - so it marks the split as
        # the reader's from then on, and the default proportions stop being
        # reasserted.
        self._panes.bind('<ButtonPress-1>', self._note_manual_resize, add='+')
        self._panes.bind('<Configure>', self._keep_default_proportions,
                         add='+')

        self.refresh()

    def _add_panel(self, weight: int) -> ctk.CTkFrame:
        """A panel frame added to the paned window at the given weight."""
        panel = ctk.CTkFrame(self._panes, corner_radius=6)
        self._panes.add(panel, weight=weight)
        self._panels.append(panel)
        return panel

    def _note_manual_resize(self, _event=None) -> None:
        """The reader has taken hold of a divider; leave the split to them."""
        self._user_sized = True

    def _keep_default_proportions(self, _event=None) -> None:
        """
        Hold the panels at their default split until the reader resizes.

        The paned window's weights govern how extra space is shared once the
        panes have a size, but not the size they open at - a pane opens at
        its content's width. So the sashes are placed by hand to the default
        2:1:4 on every layout change, until a divider is dragged.
        """
        if self._user_sized:
            return
        try:
            width = self._panes.winfo_width()
        except tk.TclError:
            return
        if width <= 1 or len(self._panels) < 3:
            return
        for index, position in enumerate(self._default_sash_positions(width)):
            try:
                self._panes.sashpos(index, position)
            except tk.TclError:
                pass

    def _default_sash_positions(self, width: int) -> List[int]:
        """The sash x-positions that split a given width by the weights."""
        total = sum(self._pane_weights)
        positions: List[int] = []
        cumulative = 0
        for weight in self._pane_weights[:-1]:
            cumulative += weight
            positions.append(int(width * cumulative / total))
        return positions

    def set_mode(self, mode: str) -> None:
        """
        Swap the board's face: the allocation matrix, or the usage grid.

        Both views share one grid cell, so the swap is a lift rather than
        a rebuild - the matrix keeps its sash positions and the grid its
        folds across the switch. The ribbon's Usage Grid toggle is the
        caller.
        """
        if mode not in ('matrix', 'grid') or mode == self._mode:
            return
        self._mode = mode
        if mode == 'grid':
            self._usage_grid.refresh()
            self._usage_grid.lift()
        else:
            self._panes.lift()
            self._keep_default_proportions()
        logger.info("Resource Planning switched to %s",
                    'the usage grid' if mode == 'grid'
                    else 'the allocation matrix')
        self._push_selection_status()

    def on_shown(self) -> None:
        """
        Called when the board is brought to the front.

        Puts the heatmap back to its left edge so it opens fully
        left-aligned rather than wherever a previous view left it scrolled,
        and settles the default panel split now that the board has a width.
        """
        if self._mode == 'grid':
            self._usage_grid.on_shown()
            return
        self._keep_default_proportions()
        try:
            self.heatmap_canvas.xview_moveto(0.0)
            self.heatmap_canvas.yview_moveto(0.0)
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _build_task_list_panel(self) -> None:
        p1 = self._add_panel(self._pane_weights[0])
        p1.grid_rowconfigure(2, weight=1)
        p1.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            p1, text="1. TASK LIST",
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=0, column=0, pady=(8, 4), padx=8, sticky="w")

        self.backlog_search = ctk.CTkEntry(p1, placeholder_text="Search...")
        self.backlog_search.grid(
            row=1, column=0, padx=8, pady=(0, 4), sticky="ew")
        self.backlog_search.bind(
            "<KeyRelease>", lambda _e: self._filter_task_list())

        theme.style_treeview(RESOURCE_BOARD_TREEVIEW_STYLE, row_height=30)
        ttk.Style().configure(RESOURCE_BOARD_TREEVIEW_STYLE, indent=20)

        self.backlog_frame = ctk.CTkFrame(p1, fg_color="transparent")
        self.backlog_frame.grid(row=2, column=0, padx=8, pady=(0, 8),
                                sticky="nsew")
        self.backlog_frame.grid_rowconfigure(0, weight=1)
        self.backlog_frame.grid_columnconfigure(0, weight=1)

        self.task_tree = ttk.Treeview(
            self.backlog_frame,
            columns=("effort", "duration", "cost", "priority", "status"),
            show="tree headings",
            style=RESOURCE_BOARD_TREEVIEW_STYLE,
            selectmode='browse',
        )
        self.task_tree.heading("#0", text="Task")
        self.task_tree.heading("effort", text="Effort")
        self.task_tree.heading("duration", text="Duration")
        self.task_tree.heading("cost", text="Cost")
        self.task_tree.heading("priority", text="Priority")
        self.task_tree.heading("status", text="Status")
        self.task_tree.column("#0", width=120, minwidth=80)
        self.task_tree.column("effort", width=60, anchor="center")
        self.task_tree.column("duration", width=60, anchor="center")
        self.task_tree.column("cost", width=70, anchor="e")
        self.task_tree.column("priority", width=60, anchor="center")
        self.task_tree.column("status", width=110, anchor="w")
        self.task_tree.grid(row=0, column=0, sticky="nsew")

        self.task_tree_scrollbar = ttk.Scrollbar(
            self.backlog_frame, orient="vertical",
            command=self.task_tree.yview)
        theme.style_scrollbar(self.task_tree_scrollbar)
        self.task_tree.configure(yscrollcommand=self.task_tree_scrollbar.set)
        self.task_tree_scrollbar.grid(row=0, column=1, sticky="ns")

        self.task_tree.bind("<<TreeviewSelect>>", self._on_task_tree_select)
        self.task_tree.bind("<<TreeviewOpen>>", self._on_task_tree_open_close)
        self.task_tree.bind("<<TreeviewClose>>", self._on_task_tree_open_close)
        self.task_tree.bind("<ButtonPress-1>", self._on_task_drag_start)
        self.task_tree.bind("<B1-Motion>", self._on_task_drag_motion)
        self.task_tree.bind("<ButtonRelease-1>", self._on_task_drag_drop)
        # Claim the wheel while the pointer is over the list, so it scrolls
        # vertically the same way the heatmap and the pool do - the tree did
        # not answer the wheel on its own here.
        self.task_tree.bind("<Enter>", self._bind_task_wheel, add='+')
        self.task_tree.bind("<Leave>", self._unbind_task_wheel, add='+')

        # The two buttons are all the inspector panel was really for;
        # its fields moved into the columns above, so the pair sits
        # under the list it acts on (issue #126)
        buttons = ctk.CTkFrame(p1, fg_color="transparent")
        buttons.grid(row=3, column=0, padx=8, pady=(0, 8), sticky="ew")
        buttons.grid_columnconfigure(0, weight=1)
        buttons.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(
            buttons, text="Assign Task",
            fg_color="#1f6aa5", hover_color="#144870",
            command=self._assign_selected,
        ).grid(row=0, column=0, padx=(0, 3), sticky="ew")

        ctk.CTkButton(
            buttons, text="De-assign",
            fg_color="#c0392b", hover_color="#962d22",
            command=self._deassign_selected,
        ).grid(row=0, column=1, padx=(3, 0), sticky="ew")

    def _bind_task_wheel(self, _event=None):
        for sequence in (MOUSEWHEEL_SEQUENCE, BUTTON4_SEQUENCE, BUTTON5_SEQUENCE):
            self.task_tree.bind_all(sequence, self._on_task_wheel, add='+')

    def _unbind_task_wheel(self, _event=None):
        for sequence in (MOUSEWHEEL_SEQUENCE, BUTTON4_SEQUENCE, BUTTON5_SEQUENCE):
            try:
                self.task_tree.unbind_all(sequence)
            except tk.TclError:
                pass

    def _on_task_wheel(self, event: tk.Event) -> str:
        delta = getattr(event, 'delta', 0)
        if delta:
            steps = -1 if delta > 0 else 1
            if abs(delta) >= 120:
                steps = int(-delta / 120)
        else:
            steps = -1 if getattr(event, 'num', 5) == 4 else 1
        self.task_tree.yview_scroll(steps, 'units')
        return 'break'

    def _build_pool_panel(self) -> None:
        p2 = self._add_panel(self._pane_weights[1])
        p2.grid_rowconfigure(2, weight=1)
        p2.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            p2, text="2. RESOURCE POOL",
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=0, column=0, pady=(8, 4), padx=8, sticky="w")

        self.pool_filter = ctk.CTkOptionMenu(
            p2, values=[ALL_TYPES_LABEL, "Named", "Generic", "Team", "Cost"])
        self.pool_filter.grid(row=1, column=0, padx=8, pady=(0, 4),
                              sticky="ew")
        self.pool_filter.set(ALL_TYPES_LABEL)
        # The heat map answers the same filter as the pool - one pick,
        # both lists (issue #127)
        self.pool_filter.configure(
            command=lambda _v: (self._filter_pool(), self._draw_heatmap()))

        self.pool_frame = ScrollFrame(p2)
        self.pool_frame.grid(row=2, column=0, padx=8, pady=(0, 8),
                             sticky="nsew")
        self.pool_frame.content.grid_columnconfigure(0, weight=1)

        # The assignee preview used to sit in the inspector panel; it
        # belongs under the pool, since a resource pick is what it reads
        # (issue #126)
        self.preview_label = ctk.CTkLabel(
            p2, text="Assignee preview:", anchor="w", justify="left",
            wraplength=160)
        self.preview_label.grid(row=3, column=0, padx=8, pady=(0, 8),
                                sticky="ew")

    def _build_heatmap_panel(self) -> None:
        p3 = self._add_panel(self._pane_weights[2])
        p3.grid_rowconfigure(1, weight=1)
        p3.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            p3, text="3. LIVE STACKING & HEATMAP",
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=0, column=0, pady=(8, 4), padx=8, sticky="w")

        self.heatmap_frame = ctk.CTkFrame(p3, fg_color="transparent")
        self.heatmap_frame.grid(row=1, column=0, padx=8, pady=(0, 8),
                                sticky="nsew")
        self.heatmap_frame.grid_rowconfigure(0, weight=1)
        self.heatmap_frame.grid_columnconfigure(0, weight=1)

        self.heatmap_canvas = tk.Canvas(
            self.heatmap_frame, bg=theme.now(theme.CHART_BG),
            highlightthickness=0)
        self.heatmap_canvas.grid(row=0, column=0, sticky="nsew")

        self.heatmap_hbar = ttk.Scrollbar(
            self.heatmap_frame, orient="horizontal",
            command=self.heatmap_canvas.xview)
        self.heatmap_vbar = ttk.Scrollbar(
            self.heatmap_frame, orient="vertical",
            command=self.heatmap_canvas.yview)
        theme.style_scrollbar(self.heatmap_hbar)
        theme.style_scrollbar(self.heatmap_vbar)
        self.heatmap_canvas.configure(
            xscrollcommand=self.heatmap_hbar.set,
            yscrollcommand=self.heatmap_vbar.set)
        self.heatmap_hbar.grid(row=1, column=0, sticky="ew")
        self.heatmap_vbar.grid(row=0, column=1, sticky="ns")

        self.heatmap_canvas.bind("<Enter>", self._bind_heatmap_wheel)
        self.heatmap_canvas.bind("<Leave>", self._unbind_heatmap_wheel)

    def _bind_heatmap_wheel(self, _event=None):
        for sequence in (MOUSEWHEEL_SEQUENCE, BUTTON4_SEQUENCE, BUTTON5_SEQUENCE):
            self.heatmap_canvas.bind_all(sequence, self._on_heatmap_wheel,
                                         add='+')

    def _unbind_heatmap_wheel(self, _event=None):
        for sequence in (MOUSEWHEEL_SEQUENCE, BUTTON4_SEQUENCE, BUTTON5_SEQUENCE):
            try:
                self.heatmap_canvas.unbind_all(sequence)
            except tk.TclError:
                pass

    def _on_heatmap_wheel(self, event: tk.Event) -> str:
        delta = getattr(event, 'delta', 0)
        if delta:
            steps = -1 if delta > 0 else 1
            if abs(delta) >= 120:
                steps = int(-delta / 120)
        else:
            steps = -1 if getattr(event, 'num', 5) == 4 else 1
        if self._pointer_over_heatmap():
            if event.state & 0x0001:  # Shift held: horizontal scroll
                self.heatmap_canvas.xview_scroll(steps, 'units')
            else:
                self.heatmap_canvas.yview_scroll(steps, 'units')
            return 'break'
        return ''

    def _pointer_over_heatmap(self) -> bool:
        try:
            under = self.winfo_containing(*self.winfo_pointerxy())
        except tk.TclError:
            return False
        if under is None:
            return False
        canvas = self.heatmap_canvas
        widget = under
        for _ in range(8):
            if widget is canvas:
                return True
            try:
                widget = widget.master
            except AttributeError:
                break
        return False

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------
    def apply_theme(self) -> None:
        theme.style_treeview(RESOURCE_BOARD_TREEVIEW_STYLE, row_height=30)
        ttk.Style().configure(RESOURCE_BOARD_TREEVIEW_STYLE, indent=20)
        background = theme.now(theme.CHART_BG)
        # apply_theme rather than a bare canvas.configure: the frame inside
        # the pool's canvas keeps the colour it sampled at construction, so
        # it has to be asked again or the cards stay on yesterday's gaps.
        self.pool_frame.apply_theme(background)
        self.heatmap_canvas.configure(background=background)
        self._filter_pool()
        self._update_preview()
        self._draw_heatmap()
        if getattr(self, '_usage_grid', None) is not None:
            self._usage_grid.apply_theme()

    def refresh(self) -> None:
        """Reload every panel from the current project state."""
        if not self.project:
            return
        try:
            self._filter_task_list()
            self._filter_pool()
            self._draw_heatmap()
            if self._selected_task_id:
                self._show_task(self._selected_task_id)
        except Exception:
            logger.exception("Could not refresh the resource board")
        usage = getattr(self, '_usage_grid', None)
        if usage is not None and self._mode == 'grid':
            usage.refresh()

    # ------------------------------------------------------------------
    # Task list (panel 1)
    # ------------------------------------------------------------------
    def _filter_task_list(self) -> None:
        search = (self.backlog_search.get() or "").lower()
        logger.debug("Filtering task list by %r", search or "<none>")

        selected = self._selected_task_id

        for child in self.task_tree.get_children():
            self.task_tree.delete(child)

        visible_ids = self._visible_task_ids_for(search)
        display_ids = self.project.display_ids()

        # The inspector panel's fields moved into the columns, so the
        # facts a pick needs sit beside the row they belong to (#126)
        from gantt_app.core.baselines import _task_cost
        repo = self.project.resource_repository

        def add_task(task: Task, parent: str = "") -> None:
            if task.id not in visible_ids:
                return
            text = f"#{display_ids.get(task.id, task.id)} {task.name}"
            values = (
                f"{self._task_effort(task):.1f}h",
                f"{self._task_duration(task)}d",
                f"${_task_cost(task, repo):g}",
                str(task.priority),
                self._task_status_text(task),
            )
            # Open unless the reader folded this branch - indented rows
            # show from the first draw, and a refresh after an assign
            # does not tuck them away again (issue #124)
            is_open = task.id not in self._closed_task_ids
            item = self.task_tree.insert(
                parent, tk.END, iid=task.id, text=text, values=values,
                open=is_open)
            if task.id == selected:
                self.task_tree.selection_set(item)
            for child in self._child_tasks(task):
                add_task(child, item)

        for root_task in self.project.get_root_tasks():
            add_task(root_task)

    def _visible_task_ids_for(self, search: str) -> Set[str]:
        """Return IDs of tasks matching the search, including their ancestors."""
        all_ids = {task.id for task in self.project.tasks}
        if not search:
            return all_ids
        matched: Set[str] = set()
        for task in self.project.tasks:
            status = self._task_status_text(task).lower()
            if (search in task.name.lower()
                    or search in task.id.lower()
                    or search in status):
                matched.add(task.id)
        if not matched:
            return set()
        visible = set(matched)
        for task_id in matched:
            parent_id = self._parent_id(task_id)
            while parent_id:
                visible.add(parent_id)
                parent_id = self._parent_id(parent_id)
        return visible

    def _parent_id(self, task_id: str) -> Optional[str]:
        task = self.project.get_task_by_id(task_id)
        return task.parent_task_id if task else None

    def _child_tasks(self, task: Task) -> List[Task]:
        return [t for t in self.project.tasks
                if t.parent_task_id == task.id]

    def _task_effort(self, task: Task) -> float:
        return sum(float(a.get("estimated_hours", 0.0))
                   for a in task.resource_assignments) or 0.0

    def _task_duration(self, task: Task) -> int:
        if task.start_date and task.end_date:
            return _working_days_between(task.start_date, task.end_date)
        return 0

    def _task_status_text(self, task: Task) -> str:
        if task.is_milestone:
            return "Status: Milestone"
        if not task.resource_assignments:
            return STATUS_UNASSIGNED
        names = self._assigned_resource_names(task)
        if names:
            return f"Status: Assigned ({', '.join(names)})"
        return "Status: Assigned"

    def _assigned_resource_names(self, task: Task) -> List[str]:
        repo = self.project.resource_repository
        names: List[str] = []
        seen: Set[str] = set()
        for assignment in task.resource_assignments:
            entity_id = assignment.get("resource_id", "")
            entity = (_entity_by_id(repo, entity_id)
                      or repo.materials.get(entity_id))
            if entity and entity.id not in seen:
                names.append(entity.name)
                seen.add(entity.id)
        return names

    def _on_task_tree_select(self, _event=None) -> None:
        selection = self.task_tree.selection()
        if selection:
            self._select_task(selection[0])

    def _on_task_tree_open_close(self, _event=None) -> None:
        for item in self.task_tree.get_children():
            self._sync_expansion(item)

    def _sync_expansion(self, item: str) -> None:
        # The iid is the item itself; item(item, 'iid') is not a real
        # option and never recorded a usable id, which is how an assign's
        # refresh came to fold every parent (issue #124)
        if self.task_tree.item(item, "open"):
            self._closed_task_ids.discard(item)
        else:
            self._closed_task_ids.add(item)
        for child in self.task_tree.get_children(item):
            self._sync_expansion(child)

    # ------------------------------------------------------------------
    # Drag and drop from the task list
    # ------------------------------------------------------------------
    def _on_task_drag_start(self, event: tk.Event) -> None:
        row = self.task_tree.identify_row(event.y)
        self._drag_task_id = row or None
        self._drag_origin = (event.x, event.y) if row else None

    def _on_task_drag_motion(self, event: tk.Event) -> None:
        if self._drag_task_id is None or self._drag_origin is None:
            return
        if self._drag_window is None:
            origin_x, origin_y = self._drag_origin
            if max(abs(event.x - origin_x), abs(event.y - origin_y)) < 5:
                return
            task = self.project.get_task_by_id(self._drag_task_id)
            if task is None:
                return
            self._drag_window = tk.Toplevel(self)
            self._drag_window.overrideredirect(True)
            self._drag_window.attributes("-alpha", 0.7)
            tk.Label(self._drag_window, text=task.name, bg="#1f6aa5",
                     fg="white", padx=8, pady=4).pack()
        self._drag_window.deiconify()
        self._move_drag_window(event)

    def _move_drag_window(self, event: tk.Event) -> None:
        if self._drag_window is None:
            return
        x = self.task_tree.winfo_rootx() + event.x + 12
        y = self.task_tree.winfo_rooty() + event.y + 12
        self._drag_window.geometry(f"+{x}+{y}")

    def _on_task_drag_drop(self, _event: tk.Event) -> None:
        was_dragging = self._drag_window is not None
        if self._drag_window:
            self._drag_window.destroy()
            self._drag_window = None

        task_id = self._drag_task_id
        self._drag_task_id = None
        self._drag_origin = None
        if task_id is None or not was_dragging:
            return

        try:
            pointer_x, pointer_y = self.winfo_pointerxy()
            target = self.winfo_containing(pointer_x, pointer_y)
        except tk.TclError:
            return

        resource_id = self._resource_id_at_widget(target)
        if resource_id:
            self._assign_task(task_id, resource_id)

    @staticmethod
    def _resource_id_at_widget(target):
        """The resource id on a widget or its nearest CustomTkinter parent."""
        parent = target
        for _ in range(6):
            if parent is None:
                break
            resource_id = getattr(parent, "_resource_id", None)
            if resource_id:
                return resource_id
            try:
                parent = parent.master
            except AttributeError:
                break
        return None

    # ------------------------------------------------------------------
    # Selection
    # ------------------------------------------------------------------
    def _select_task(self, task_id: str) -> None:
        self._selected_task_id = task_id
        self._status_subject = ('task', task_id)
        self._show_task(task_id)
        # The pick is one half of what the heat map overlays - the
        # projected load follows the selection, not the next refresh
        # (issue #127)
        self._draw_heatmap()
        self._push_selection_status()
        logger.debug("Resource board selected task %s", task_id)

    def _show_task(self, task_id: str) -> None:
        """
        A task pick: the fields show in the list's own columns now, so
        what updates is the assignee preview (issue #126).
        """
        if self.project.get_task_by_id(task_id) is None:
            return
        self._update_preview()

    def _update_preview(self) -> None:
        task = self.project.get_task_by_id(self._selected_task_id or "")
        resource = _entity_by_id(self.project.resource_repository,
                                 self._selected_resource_id or "")
        if task and resource:
            resources = list(self.project.resource_repository.resources.values())
            if isinstance(resource, CostResource):
                self.preview_label.configure(
                    text=f"Assignee preview: {resource.name} - fixed "
                         f"cost, the amount is entered on assignment",
                    text_color=theme.now(theme.GRID_TEXT))
                return
            if isinstance(resource, TeamPool):
                capacity = resource.calculate_effective_capacity(resources)
                used = sum(_team_load_for_date(
                    resource, resources, self.project).values())
            else:
                used, capacity = self._resource_used(resource)
            assigned = any(a.get("resource_id") == resource.id
                           for a in task.resource_assignments)
            projected = used if assigned else used + (self._task_effort(task) or 8.0)
            badge, colour, pct = _status_badge(projected, capacity)
            state = " OVERLOADED" if pct > 100 else " loaded"
            text = (f"{badge} {projected:g} / {capacity:g} hrs "
                    f"({pct:.0f}%{state})")
            self.preview_label.configure(
                text=f"Assignee preview: {resource.name} - {text}",
                text_color=colour)
        else:
            self.preview_label.configure(
                text="Assignee preview: select a resource",
                text_color=theme.now(theme.GRID_TEXT))

    # ------------------------------------------------------------------
    # Resource pool
    # ------------------------------------------------------------------
    def _pool_filter_keeps(self, entity) -> bool:
        """
        Whether the pool's type filter lets this entity show.

        One predicate for both pool and heat map, which is what "the two
        lists kept in sync" means (issue #127): a filter that hid a card
        but left its heat-map row - or the other way round - would be
        answering two different questions with one switch.
        """
        selected_filter = self.pool_filter.get()
        is_team = isinstance(entity, TeamPool)
        is_cost = isinstance(entity, CostResource)
        if selected_filter == "Cost":
            return is_cost
        if is_cost:
            # A cost resource only answers "Cost" or "All Types"
            return selected_filter == ALL_TYPES_LABEL
        if selected_filter == "Named":
            # A team is neither named nor generic - asking it for a
            # resource_type it does not have only raises (issue #127)
            return not is_team and entity.resource_type == ResourceType.NAMED
        if selected_filter == "Generic":
            return not is_team and entity.resource_type == ResourceType.GENERIC
        if selected_filter == "Team":
            return is_team
        return True

    def _filter_pool(self) -> None:
        selected_filter = self.pool_filter.get()
        logger.debug("Filtering resource pool by %r", selected_filter)
        repo = self.project.resource_repository
        resources = list(repo.resources.values())

        for child in self.pool_frame.content.winfo_children():
            child.destroy()

        row = 0
        entities = (list(repo.resources.values())
                    + list(repo.teams.values()) + list(repo.costs.values()))
        for entity in entities:
            is_team = isinstance(entity, TeamPool)
            is_cost = isinstance(entity, CostResource)
            if not self._pool_filter_keeps(entity):
                continue

            text = self._pool_card_text(entity, is_team, is_cost, resources)

            card = ctk.CTkButton(
                self.pool_frame.content,
                text=text,
                anchor="w",
                command=lambda e=entity.id: self._select_resource(e),
            )
            card._resource_id = entity.id
            card._text_label.configure(wraplength=150, justify="left")
            card.grid(row=row, column=0, pady=3, padx=2, sticky="ew")
            if entity.id == self._selected_resource_id:
                card.configure(fg_color="#1f6aa5")
            row += 1

    def _pool_card_text(self, entity, is_team: bool, is_cost: bool,
                        resources) -> str:
        """The summary one resource-pool card shows."""
        if is_cost:
            committed = _cost_committed(entity.id, self.project)
            return (f"{entity.name} (COST)\n"
                    f"${committed:g} committed")

        if is_team:
            capacity = entity.calculate_effective_capacity(resources)
            used = sum(_team_load_for_date(
                entity, resources, self.project).values())
        else:
            used, capacity = self._resource_used(entity)

        badge, _colour, pct = _status_badge(used, capacity)
        load_text = f"{used:g} / {capacity:g} hrs ({pct:.0f}%)"
        kind = "TEAM" if is_team else entity.resource_type.value.upper()
        return f"{badge} {entity.name} ({kind})\n{load_text}"

    def _resource_used(self, resource: Resource) -> tuple:
        task_hours = sum(
            _daily_load_for_resource(resource, self.project).values())
        allocation_hours = (sum(resource.team_memberships.values())
                            * resource.weekly_capacity_hours)
        return task_hours + allocation_hours, resource.weekly_capacity_hours

    def _select_resource(self, entity_id: str) -> None:
        self._selected_resource_id = entity_id
        self._status_subject = ('entity', entity_id)
        self._filter_pool()
        self._update_preview()
        # Same as in _select_task: the heat map's projected overlay reads
        # both picks, so it redraws when either moves (issue #127)
        self._draw_heatmap()
        self._push_selection_status()
        logger.debug("Resource board selected resource %s", entity_id)

    # ------------------------------------------------------------------
    # Heatmap
    # ------------------------------------------------------------------
    def _projected_daily_load(
        self,
        task: Optional[Task],
        resource: Optional[Resource],
    ) -> Dict[date, float]:
        """Simulated daily load if *task* were assigned to *resource*."""
        load: Dict[date, float] = {}
        if task is None or resource is None:
            return load
        effort = self._task_effort(task) or 8.0
        start = task.start_date
        end = task.end_date or start
        if not start or not end:
            return load
        calendar = self.project.calendar_for(task)
        raw_workdays = [
            start + timedelta(days=i)
            for i in range((end - start).days + 1)
        ]
        workdays = [
            (d.date() if isinstance(d, datetime) else d)
            for d in raw_workdays
            if calendar.is_working_day(d)
        ]
        if not workdays:
            return load
        per_day = effort / len(workdays)
        return dict.fromkeys(workdays, per_day)

    def _draw_heatmap(self) -> None:
        canvas = self.heatmap_canvas
        canvas.delete("all")
        logger.debug("Drawing resource heatmap")

        repo = self.project.resource_repository
        # The same entities the pool lists, under the same type filter:
        # the two views answer one question, so a row one hides the
        # other hides too (issue #127). Cost resources draw a row of
        # empty cells - they commit money, not hours.
        entities = self._heatmap_entities(repo)
        if not entities:
            canvas.create_text(
                80, 30, text="No resources loaded",
                fill=theme.now(theme.GRID_TEXT), anchor="w")
            canvas.configure(scrollregion=canvas.bbox("all"))
            return

        selected_task = self.project.get_task_by_id(
            self._selected_task_id or "")
        selected_resource = _entity_by_id(
            repo, self._selected_resource_id or "")
        projected = self._projected_daily_load(selected_task, selected_resource)

        days = self._heatmap_days()
        day_width = 100
        row_height = 50
        left = 160
        right = left + len(days) * day_width + 8
        bottom = 40 + len(entities) * row_height + 8

        for col, day in enumerate(days):
            x = left + col * day_width
            canvas.create_text(
                x + day_width // 2, 15,
                text=day.strftime("%a %d %b"),
                fill=theme.now(theme.GRID_TEXT), font=("Arial", 10, "bold"))

        resources = list(repo.resources.values())
        for row, entity in enumerate(entities):
            y = 40 + row * row_height
            capacity_per_day, loads = self._heatmap_loads(
                entity, resources, days, selected_resource, projected)
            self._draw_heatmap_row(
                canvas, entity, y, capacity_per_day, loads, days,
                left, day_width, row_height)

        canvas.configure(scrollregion=(0, 0, right, bottom))

    def _heatmap_entities(self, repo):
        """The resources, teams and costs passing the pool type filter."""
        return [entity
                for entity in (list(repo.resources.values())
                               + list(repo.teams.values())
                               + list(repo.costs.values()))
                if self._pool_filter_keeps(entity)]

    def _heatmap_days(self):
        """The date span the heatmap draws."""
        starts = [(task.start_date.date()
                   if isinstance(task.start_date, datetime)
                   else task.start_date)
                  for task in self.project.tasks if task.start_date]
        ends = [((task.end_date or task.start_date).date()
                 if isinstance(task.end_date or task.start_date, datetime)
                 else task.end_date or task.start_date)
                for task in self.project.tasks if task.start_date]
        if starts:
            earliest = min(starts)
            latest = max(ends)
        else:
            earliest = latest = date.today()
        return [earliest + timedelta(days=i)
                for i in range((latest - earliest).days + 1)]

    def _heatmap_loads(self, entity, resources, days,
                       selected_resource, projected):
        """The capacity and daily load one heatmap row draws."""
        if isinstance(entity, CostResource):
            capacity_per_day, loads = {}, {}
        elif isinstance(entity, TeamPool):
            capacity_per_day = entity.calculate_daily_capacity(resources)
            loads = _team_load_for_date(entity, resources, self.project)
        else:
            capacity_per_day = entity.daily_capacity_hours
            loads = _daily_load_for_resource(entity, self.project)
            allocation = sum(entity.team_memberships.values())
            if allocation:
                for day in days:
                    weekday = DAYS[day.weekday()]
                    loads[day] = (loads.get(day, 0.0)
                                  + capacity_per_day[weekday] * allocation)

        if entity.id == getattr(selected_resource, "id", None) and projected:
            for day, hours in projected.items():
                loads[day] = loads.get(day, 0.0) + hours
        return capacity_per_day, loads

    def _draw_heatmap_row(self, canvas, entity, y, capacity_per_day, loads,
                          days, left, day_width, row_height):
        """Draw one entity's label and every day cell in its row."""
        canvas.create_text(
            10, y + row_height // 2,
            text=entity.name,
            fill=theme.now(theme.GRID_TEXT), anchor="w", width=150)
        is_cost = isinstance(entity, CostResource)
        for col, day in enumerate(days):
            x = left + col * day_width
            weekday = DAYS[day.weekday()]
            cap = float(capacity_per_day.get(weekday, 0.0))
            used = float(loads.get(day, 0.0))
            self._draw_heatmap_cell(
                canvas, x, y, day_width, row_height, cap, used, is_cost)

    @staticmethod
    def _draw_heatmap_cell(canvas, x, y, day_width, row_height,
                           cap, used, is_cost):
        """Draw one load cell, coloured by use against capacity."""
        if used > cap:
            colour = "#e74c3c"
        elif used >= cap * 0.85:
            colour = "#f1c40f"
        else:
            colour = "#2ecc71" if used > 0 else "#d5dbdb"

        canvas.create_rectangle(
            x + 2, y + 2, x + day_width - 2, y + row_height - 2,
            fill=colour, outline=theme.now(theme.GRID_TEXT))

        # A cost row holds no hours - the cells stay grey and blank where a
        # resource row would label its load
        label = "" if is_cost else f"{used:.1f}h"
        if cap > 0:
            label += f" / {cap:.0f}h"
        canvas.create_text(
            x + day_width // 2, y + row_height // 2,
            text=label,
            fill="#ffffff" if colour != "#d5dbdb" else "#2c3e50",
            font=("Arial", 9))

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def _assign_task(self, task_id: str, resource_id: str) -> None:
        task = self.project.get_task_by_id(task_id)
        resource = _entity_by_id(self.project.resource_repository, resource_id)
        if not task or not resource:
            self._say("Select both a task and a resource first.")
            return

        if isinstance(resource, CostResource):
            self._assign_cost(task, resource)
            return

        if any(a.get("resource_id") == resource.id
               for a in task.resource_assignments):
            self._say(f"{resource.name} is already assigned to this task.")
            return

        # The split is asked here rather than assumed: assigning from this
        # board used to land every resource at 100% of their week, with the
        # only way to say less buried in the task editor (issue #99).
        split = self._ask_assignment_split(resource)
        if split is None:
            return

        # Effort-driven decides what the new resource does to a resourced,
        # auto-scheduled task: work conserved shortens the duration,
        # duration conserved grows the work - the same maths the task
        # editor's save runs (issue #30). Seeding the new assignment at zero
        # hours is what lets the engine see the roster change; a task the
        # maths does not govern keeps the effort it always got.
        from gantt_app.core import effort as eff
        hpd = getattr(self.project, 'hours_per_day', eff.DEFAULT_HOURS_PER_DAY)
        old_state = eff.state_from_task(task, hpd)
        managed = (eff.logic_applies(old_state) and not task.is_container
                   and old_state.total_units > 0)

        probe = copy.copy(task)
        probe.resource_assignments = [dict(a) for a in task.resource_assignments]
        probe.resource_assignments.append({
            "resource_id": resource.id,
            "estimated_hours": 0.0 if managed else (self._task_effort(task)
                                                    or 8.0),
            "resource_split": split,
        })

        duration = task.duration
        if managed:
            new_state = eff.state_from_task(probe, hpd)
            _result, conflict = eff.reconcile(old_state, new_state)
            if conflict is None:
                eff.write_state_to_task(new_state, probe, hpd)
                duration = probe.duration

        if self.project_tracker:
            self.project_tracker.update_task(
                task_id,
                resource_assignments=probe.resource_assignments,
                duration=duration)
        else:
            task.resource_assignments = probe.resource_assignments
            task.duration = duration

        logger.info("Assigned %r to task %s (%s)",
                    resource.name, task.id, task.name)
        self._say(f"Assigned {resource.name} to {task.name}.")
        self._changed()

    def _ask_assignment_split(self, resource) -> Optional[float]:
        """
        How much of the resource's week this task takes, asked on the spot.

        Units in Microsoft Project's terms: 30 is a third of their time,
        100 is all of it. The same on-the-spot question _assign_cost asks
        for an expense's amount (issue #99). None when cancelled.
        """
        from tkinter import simpledialog
        percent = simpledialog.askfloat(
            "Assign Resource",
            f"How much of {resource.name}'s time does this task take?\n"
            "30 is a third of their week; 100 is all of it.",
            initialvalue=100.0, minvalue=0.0, parent=self)
        if percent is None:
            return None
        return float(percent)

    def _assign_cost(self, task: Task, resource: CostResource) -> None:
        """
        Attach a cost resource to a task, amount asked for on the spot.

        Cost assignments are expense lines rather than roster entries, so
        the duplicate check does not apply - the same "Flight" can sit on
        a task twice, once per traveller - and no effort or duration math
        runs: the money is duration-free by definition.
        """
        from tkinter import simpledialog
        amount = simpledialog.askfloat(
            "Assign Cost",
            f"Amount for {resource.name} on {task.name}:",
            minvalue=0.0, parent=self)
        if amount is None:
            return

        assignments = [dict(a) for a in task.resource_assignments]
        assignments.append({
            "resource_id": resource.id,
            "kind": "cost",
            "cost": float(amount),
            "actual_cost": 0.0,
        })
        if self.project_tracker:
            self.project_tracker.update_task(
                task.id, resource_assignments=assignments)
        else:
            task.resource_assignments = assignments

        logger.info("Assigned cost resource %r ($%g) to task %s (%s)",
                    resource.name, amount, task.id, task.name)
        self._say(f"Assigned {resource.name} (${amount:g}) to {task.name}.")
        self._changed()

    def _assign_selected(self) -> None:
        self._assign_task(self._selected_task_id or "",
                          self._selected_resource_id or "")

    def _deassign_selected(self) -> None:
        task = self.project.get_task_by_id(self._selected_task_id or "")
        if not task:
            self._say("Select an assigned task first.")
            return

        if not task.resource_assignments:
            self._say("The selected task has no assignments.")
            return

        count = len(task.resource_assignments)
        if self.project_tracker:
            self.project_tracker.update_task(task_id=task.id,
                                             resource_assignments=[])
        else:
            task.resource_assignments.clear()
        logger.info("Cleared %d assignment(s) from task %s (%s)",
                    count, task.id, task.name)
        self._say(f"De-assigned {count} resource(s) from {task.name}.")
        self._selected_resource_id = None
        self._changed()

    def _changed(self) -> None:
        """Tell the app the project changed, then redraw this board."""
        if self.on_project_changed:
            self.on_project_changed()
        self.refresh()

    def _say(self, message: str) -> None:
        logger.info(message)
        if self.on_status:
            self.on_status(message)

    # ------------------------------------------------------------------
    # What the status bar shows
    # ------------------------------------------------------------------
    def selection_status(self) -> Optional[str]:
        """
        The status-bar line for whatever was picked last, or None.

        In grid mode the usage grid answers for its own cursor row; on
        the matrix the latest pick wins between the task list's task and
        the pool's resource.
        """
        if self._mode == 'grid':
            return self._usage_grid.selection_status()
        kind, ident = self._status_subject or ('', '')
        if kind == 'entity':
            entity = _entity_by_id(self.project.resource_repository, ident)
            if entity is not None:
                return entity_status_line(entity, self.project)
        if kind == 'task':
            task = self.project.get_task_by_id(ident)
            if task is not None:
                return task_status_line(task)
        return None

    def _push_selection_status(self) -> None:
        """Tell the status bar what is selected now, if it is listening."""
        if self.on_status:
            self.on_status(self.selection_status() or "Ready")

    def focus_view(self) -> None:
        """
        Give the board's main list the keyboard, for when the view
        comes to the top.

        Arrow keys work the moment the view is showing instead of
        needing a row clicked first (issue #116). The grid face and the
        matrix face each have their own list, so the one showing is the
        one focused. A list with no keyboard cursor gets the first
        row's; the selection already there is left as it was.
        """
        grid = getattr(self, '_usage_grid', None)
        tree = grid.tree if self._mode == 'grid' and grid is not None \
            else self.task_tree
        try:
            if not tree.focus():
                rows = tree.get_children('')
                if rows:
                    tree.focus(rows[0])
            # focus_force: see DragDropTaskList.focus_view.
            tree.focus_force()
        except tk.TclError:
            logger.debug("Could not focus the resource board")
