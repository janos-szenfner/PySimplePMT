import copy
import tkinter as tk
from datetime import date
from tkinter import ttk
from typing import Callable, Optional

import customtkinter as ctk

from gantt_app.utils.shortcuts import (
    IS_MACOS, any_key_with, bind_all, is_key, modifiers_held,
)
from gantt_app.core.resource_model import (
    DAYS, DAY_LABELS, FTE_WEEKLY_HOURS, AccrueAt, CostResource,
    DaysOffRange, MaterialResource, Resource, ResourceType,
    SchedulePattern, TeamPool, capacity_from_entry, default_daily_capacity,
)
from gantt_app.utils.log import get_logger
from gantt_app.views import dialogs as messagebox
from gantt_app.views.datepicker import DateEntry
from gantt_app.views.modal import grab_when_visible, take_grab
from gantt_app.views import theme
from tkinter import simpledialog


logger = get_logger(__name__)


DAILY_HOURS_LABEL = 'Daily Hours'
WEEKLY_HOURS_LABEL = 'Weekly Hours'
START_DATE_LABEL = 'Start Date'
END_DATE_LABEL = 'End Date'
GENERAL_SETTINGS_LABEL = 'General Settings'
ASSIGNED_TEAMS_LABEL = 'Assigned Teams'
RESOURCE_NAME_LABEL = 'Resource Name'
ACCRUE_AT_LABEL = 'Accrue At'
TEAM_NAME_LABEL = 'Team Name'
NO_TEAMS_TO_ADD_LABEL = '(no teams to add)'
SELECT_RESOURCE_TO_ADD_LABEL = 'Select Resource to Add...'
SEARCH_FILTER_LABEL = 'SEARCH & FILTER:'
CAPACITY_UNITS = ("FTE", DAILY_HOURS_LABEL, WEEKLY_HOURS_LABEL)
TYPE_LABELS = {
    ResourceType.NAMED: "Named (Person)",
    ResourceType.GENERIC: "Generic (Role Placeholder)",
}
TYPE_VALUES = {label: kind for kind, label in TYPE_LABELS.items()}


def _field(parent, label, widget, row):
    ctk.CTkLabel(parent, text=label, anchor=tk.W,
                 font=("Arial", 11, "bold")).grid(
                     row=row, column=0, padx=(12, 8), pady=6, sticky="w")
    widget.grid(row=row, column=1, padx=(0, 12), pady=6, sticky="ew")


def _set_entry(entry, value):
    entry.delete(0, tk.END)
    entry.insert(0, str(value))


def _number(entry, label, default=0.0):
    text = entry.get().strip().rstrip("%")
    try:
        value = float(text) if text else default
    except ValueError as error:
        raise ValueError(f"{label} must be a number.") from error
    if value < 0:
        raise ValueError(f"{label} cannot be negative.")
    return value


def _schedule_short(pattern):
    return {
        SchedulePattern.STANDARD: "Standard (M-F)",
        SchedulePattern.FULL_WEEK: "Full Week (M-Sun)",
        SchedulePattern.WEEKEND_ONLY: "Weekend Only",
        SchedulePattern.CONTINUOUS: "24/7 Continuous",
        SchedulePattern.CUSTOM: "Custom",
    }[pattern]


def _daily_summary(values):
    active = [(index, DAY_LABELS[index], values[day])
              for index, day in enumerate(DAYS) if values[day] > 0]
    if not active:
        return "0h/day"
    hours = {value for _index, _label, value in active}
    if len(hours) != 1:
        return f"{sum(values.values()):g}h/week (custom)"
    indices = [index for index, _label, _value in active]
    labels = [label for _index, label, _value in active]
    days = (f"{labels[0]}-{labels[-1]}"
            if indices == list(range(indices[0], indices[-1] + 1))
            else ", ".join(labels))
    return f"{active[0][2]:g}h/day ({days})"


def allocation_status(percentage):
    if percentage == 0:
        return "Free", ("#dcfce7", "#14532d"), "#22c55e"
    if percentage <= 80:
        return "Optimal", ("#dcfce7", "#14532d"), "#22c55e"
    if percentage <= 100:
        return "Full capacity", ("#fef3c7", "#713f12"), "#eab308"
    return "Over capacitated", ("#fee2e2", "#7f1d1d"), "#ef4444"


def _allocation_tag(percentage: float) -> str:
    """Tag name for the DataGrid row colour of an allocation percentage."""
    if percentage > 100:
        return "overallocated"
    if percentage >= 81:
        return "fully_allocated"
    return "available"


class _ControlValue:
    """Lightweight mutable wrapper used for grid-based form controls."""

    def __init__(self, value):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


class _MemberSplitVar:
    """Compatibility shim that mirrors the old per-row CTk StringVar."""

    def __init__(self, dialog, resource_id):
        self.dialog = dialog
        self.resource_id = resource_id

    def set(self, value):
        text = str(value).strip().rstrip("%")
        try:
            split = float(text) if text else 0
        except ValueError:
            return
        if split < 0:
            return
        self.dialog.allocations[self.resource_id] = split
        self.dialog._update_team_summary()
        self.dialog._paint_member_row(self.resource_id, split)


class _MemberEntryFake:
    """Stand-in for the old per-row split CTkEntry used by legacy tests."""

    def __init__(self):
        self._allocation_status = ""
        self._border_color = ""

    def cget(self, name):
        if name == "border_color":
            return self._border_color
        return ""


class DataGrid(ctk.CTkFrame):
    def __init__(self, master, columns, on_select, on_double_click=None,
                 **kwargs):
        super().__init__(master, **kwargs)
        self.columns = columns
        self.on_select = on_select
        self.on_double_click = on_double_click
        self._selected_id = None
        self._row_ids = []
        # The names must not be '#0', '#1'... : '#0' is the tree column,
        # which show="headings" hides, so a column named it lost its
        # heading while its values still showed - every cell landing one
        # header to the left of where it was meant (issue #54).
        self.tree = ttk.Treeview(
            self, show="headings",
            columns=tuple(f"c{index}" for index in range(len(columns))))
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self.tree.yview)
        theme.style_scrollbar(self.scrollbar)
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=self.scrollbar.set)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        for index, (name, width, weight, anchor) in enumerate(columns):
            self.tree.heading(f"c{index}", text=name, anchor=anchor)
            self.tree.column(
                f"c{index}", width=width, minwidth=width,
                anchor=anchor, stretch=weight > 0)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        if on_double_click:
            self.tree.bind("<Double-1>", self._on_double_click)
        self._configure_style()

    @property
    def selected_id(self):
        return self._selected_id

    def _configure_style(self):
        """Configure only the per-instance tags and style name."""
        row = theme.now(theme.GRID_ROW_BG)
        self.tree.tag_configure("even", background=row)
        self.tree.tag_configure(
            "odd", background=theme.now(theme.GRID_ROW_ALT))
        self.tree.tag_configure(
            "available",
            background=theme.now(("#dcfce7", "#14532d")),
            foreground=theme.now(("#14532d", "#dcfce7")))
        self.tree.tag_configure(
            "fully_allocated",
            background=theme.now(("#fef3c7", "#713f12")),
            foreground=theme.now(("#713f12", "#fef3c7")))
        self.tree.tag_configure(
            "overallocated",
            background=theme.now(("#fee2e2", "#7f1d1d")),
            foreground=theme.now(("#7f1d1d", "#fee2e2")))
        self.tree.configure(style="DataGrid.Treeview")

    def clear(self):
        self.tree.delete(*self.tree.get_children())
        self._row_ids = []
        self._selected_id = None

    def add_row(self, item_id, values, tags=()):
        display_values = []
        for value in values:
            text = value[0] if isinstance(value, tuple) else value
            display_values.append(text)
        band = "even" if len(self._row_ids) % 2 == 0 else "odd"
        row_tags = tuple(tags) if tags else (band,)
        self.tree.insert("", "end", iid=item_id, values=tuple(display_values),
                        tags=row_tags)
        self._row_ids.append(item_id)

    def _on_select(self, _event):
        selection = self.tree.selection()
        if selection:
            self._selected_id = selection[0]
            self.on_select(selection[0])

    def _on_double_click(self, event):
        item_id = self.tree.identify_row(event.y)
        if item_id and self.on_double_click:
            self.on_double_click(item_id)
        return "break"

    def select(self, item_id, notify=True):
        if item_id not in self.tree.get_children():
            return
        self.tree.selection_set(item_id)
        self.tree.focus(item_id)
        self._selected_id = item_id
        if notify:
            self.on_select(item_id)


class BaseEditorModal(ctk.CTkToplevel):
    WINDOW_GEOMETRY = "900x680"

    TASK_COLUMNS = (
        ("Task ID", 80, 0, tk.CENTER),
        ("Task Name", 180, 1, tk.W),
        ("Project", 120, 1, tk.W),
        (START_DATE_LABEL, 110, 0, tk.CENTER),
        (END_DATE_LABEL, 110, 0, tk.CENTER),
        ("Allocated Hours", 120, 0, tk.CENTER),
    )

    def __init__(self, master, title, tabs, on_apply):
        super().__init__(master)
        self.on_apply = on_apply
        self.title(title)
        self.geometry(self.WINDOW_GEOMETRY)
        self.minsize(760, 560)
        self.transient(master.winfo_toplevel())
        self.bind("<Escape>", lambda _event: self.destroy())
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill=tk.BOTH, expand=True, padx=14, pady=(14, 6))
        self.tabs = {name: self.tabview.add(name) for name in tabs}
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill=tk.X, padx=14, pady=(0, 14))
        ctk.CTkButton(footer, text="Cancel", width=100,
                      command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ctk.CTkButton(footer, text="Save & Apply", width=120,
                      command=self.save_and_apply).pack(side=tk.RIGHT)
        self.problem_label = ctk.CTkLabel(
            footer, text="", text_color="#c0392b", anchor=tk.W)
        self.problem_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        take_grab(self)
        self.after_idle(self.focus_set)

    def fail(self, message):
        self.problem_label.configure(text=message)

    def save_and_apply(self):
        raise NotImplementedError

    def _validate_split(self, value):
        text = str(value).strip().rstrip("%")
        if not text:
            return 0.0
        try:
            split = float(text)
        except ValueError as error:
            raise ValueError("Split percentage must be a number.") from error
        if split < 0:
            raise ValueError("Split percentage cannot be negative.")
        return split


class ResourceEditorModal(BaseEditorModal):
    def __init__(self, master, repo, resource=None, on_apply=None):
        self.repo = repo
        self.resource = resource
        self.days_off = list(resource.days_off) if resource else []
        self.team_controls = {}
        self._selected_team_id = None
        self._updating_capacity = False
        title = f"Resource Editor: {resource.name}" if resource else "Create Resource"
        super().__init__(master, title,
                         (GENERAL_SETTINGS_LABEL, "Days Off", ASSIGNED_TEAMS_LABEL,
                          "Assigned Tasks (Read-Only)"), on_apply)
        self._build_general()
        self._build_days_off()
        self._build_teams()
        self._build_tasks()
        if resource:
            self._load_resource()
        else:
            self._apply_pattern(SchedulePattern.STANDARD.value)

    def _build_general(self):
        tab = self.tabs[GENERAL_SETTINGS_LABEL]
        tab.grid_columnconfigure(1, weight=1)
        self.name_entry = ctk.CTkEntry(tab)
        _field(tab, RESOURCE_NAME_LABEL, self.name_entry, 0)
        # A named person's short form, gridded by hand so the row can be
        # hidden when the type is Generic - initials belong to a name.
        self.initials_label = ctk.CTkLabel(
            tab, text="Initials", anchor=tk.W, font=("Arial", 11, "bold"))
        self.initials_label.grid(row=1, column=0, padx=(12, 8), pady=6,
                                 sticky="w")
        self.initials_entry = ctk.CTkEntry(tab, placeholder_text="e.g. JD")
        self.initials_entry.grid(row=1, column=1, padx=(0, 12), pady=6,
                                 sticky="ew")
        self.type_menu = ctk.CTkOptionMenu(
            tab, values=list(TYPE_VALUES), command=self._type_changed)
        self.type_menu.set(TYPE_LABELS[ResourceType.NAMED])
        _field(tab, "Resource Type", self.type_menu, 2)
        self.role_entry = ctk.CTkEntry(tab)
        _field(tab, "Role / Skill Tag", self.role_entry, 3)
        self.schedule_menu = ctk.CTkOptionMenu(
            tab, values=[pattern.value for pattern in SchedulePattern],
            command=self._apply_pattern)
        self.schedule_menu.set(SchedulePattern.STANDARD.value)
        _field(tab, "Work Schedule Pattern", self.schedule_menu, 4)

        capacity = ctk.CTkFrame(tab, fg_color="transparent")
        self.capacity_unit = ctk.CTkSegmentedButton(
            capacity, values=list(CAPACITY_UNITS), command=self._unit_changed)
        self.capacity_unit.set(WEEKLY_HOURS_LABEL)
        self.capacity_unit.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.capacity_entry = ctk.CTkEntry(capacity, width=90)
        self.capacity_entry.pack(side=tk.RIGHT, padx=(8, 0))
        self.capacity_entry.bind("<FocusOut>", self._capacity_changed)
        self.capacity_entry.bind("<Return>", self._capacity_changed)
        _field(tab, "Capacity Unit & Value", capacity, 5)

        day_frame = ctk.CTkFrame(tab, fg_color="transparent")
        self.daily_entries = {}
        for column, (day, label) in enumerate(zip(DAYS, DAY_LABELS)):
            day_frame.grid_columnconfigure(column, weight=1, uniform="days")
            cell = ctk.CTkFrame(day_frame, fg_color="transparent")
            cell.grid(row=0, column=column, padx=2, sticky="ew")
            ctk.CTkLabel(cell, text=label).pack()
            entry = ctk.CTkEntry(cell, width=55)
            entry.pack(fill=tk.X)
            entry.bind("<FocusOut>", self._daily_changed)
            entry.bind("<Return>", self._daily_changed)
            self.daily_entries[day] = entry
        _field(tab, "Day-by-Day Capacity", day_frame, 6)
        self.capacity_summary = ctk.CTkLabel(tab, text="", anchor=tk.W)
        self.capacity_summary.grid(row=7, column=1, padx=(0, 12), sticky="w")
        self.rate_entry = ctk.CTkEntry(tab)
        _field(tab, "Std. Rate ($/hr)", self.rate_entry, 8)
        self.overtime_entry = ctk.CTkEntry(tab)
        _field(tab, "Ovt. Rate ($/hr)", self.overtime_entry, 9)
        self.use_cost_entry = ctk.CTkEntry(tab)
        _field(tab, "Cost per Use ($)", self.use_cost_entry, 10)
        self.accrue_menu = ctk.CTkOptionMenu(
            tab, values=[accrue.value for accrue in AccrueAt])
        self.accrue_menu.set(AccrueAt.PRORATED.value)
        _field(tab, ACCRUE_AT_LABEL, self.accrue_menu, 11)

    def _type_changed(self, _label=None):
        """Initials belong to a named person; a generic role has none."""
        named = TYPE_VALUES[self.type_menu.get()] == ResourceType.NAMED
        for widget in (self.initials_label, self.initials_entry):
            widget.grid() if named else widget.grid_remove()

    def _daily_values(self):
        values = {}
        for day, entry in self.daily_entries.items():
            value = _number(entry, f"{day.title()} capacity")
            if value > 24:
                raise ValueError("Daily capacity cannot exceed 24 hours.")
            values[day] = value
        return values

    def _set_daily(self, values):
        self._updating_capacity = True
        for day, entry in self.daily_entries.items():
            _set_entry(entry, f"{values[day]:g}")
        self._updating_capacity = False
        weekly = sum(values.values())
        fte = weekly / FTE_WEEKLY_HOURS
        self.capacity_summary.configure(
            text=(f"{weekly:g} hours/week | {fte:.2f} FTE | "
                  f"Max Units {fte * 100:g}%"))

    def _apply_pattern(self, value):
        values = default_daily_capacity(SchedulePattern.read(value))
        self._set_daily(values)
        self._set_capacity_value(sum(values.values()))

    def _set_capacity_value(self, weekly):
        unit = self.capacity_unit.get()
        active = len([value for value in self._daily_values().values() if value]) or 1
        if unit == "FTE":
            value = weekly / FTE_WEEKLY_HOURS
        elif unit == DAILY_HOURS_LABEL:
            value = weekly / active
        else:
            value = weekly
        _set_entry(self.capacity_entry, f"{value:.2f}".rstrip("0").rstrip("."))

    def _unit_changed(self, _value=None):
        try:
            self._set_capacity_value(sum(self._daily_values().values()))
        except ValueError as error:
            self.fail(str(error))

    def _capacity_changed(self, _event=None):
        try:
            value = _number(self.capacity_entry, "Capacity")
            pattern = SchedulePattern.read(self.schedule_menu.get())
            if pattern == SchedulePattern.CUSTOM:
                current = self._daily_values()
                total = sum(current.values())
                active = len([hours for hours in current.values() if hours]) or 7
                unit = self.capacity_unit.get()
                if unit == "FTE":
                    target = value * FTE_WEEKLY_HOURS
                elif unit == DAILY_HOURS_LABEL:
                    target = value * active
                else:
                    target = value
                values = ({day: hours * target / total for day, hours in current.items()}
                          if total else dict.fromkeys(DAYS, target / 7))
            else:
                values = capacity_from_entry(pattern, value,
                                             self.capacity_unit.get())
            self._set_daily(values)
        except ValueError as error:
            self.fail(str(error))

    def _daily_changed(self, _event=None):
        if self._updating_capacity:
            return
        try:
            values = self._daily_values()
            self.schedule_menu.set(SchedulePattern.CUSTOM.value)
            self._set_daily(values)
            self._set_capacity_value(sum(values.values()))
        except ValueError as error:
            self.fail(str(error))

    DAYS_OFF_COLUMNS = (
        (START_DATE_LABEL, 120, 0, tk.CENTER),
        (END_DATE_LABEL, 120, 0, tk.CENTER),
        ("Reason", 260, 1, tk.W),
    )

    def _build_days_off(self):
        tab = self.tabs["Days Off"]
        bar = ctk.CTkFrame(tab, fg_color="transparent")
        bar.pack(fill=tk.X, padx=8, pady=8)
        start_field = ctk.CTkFrame(bar, fg_color="transparent")
        start_field.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)
        ctk.CTkLabel(start_field, text=START_DATE_LABEL, anchor=tk.W).pack(fill=tk.X)
        self.day_off_start = DateEntry(start_field)
        self.day_off_start.pack(fill=tk.X)
        end_field = ctk.CTkFrame(bar, fg_color="transparent")
        end_field.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)
        ctk.CTkLabel(end_field, text=END_DATE_LABEL, anchor=tk.W).pack(fill=tk.X)
        self.day_off_end = DateEntry(end_field)
        self.day_off_end.pack(fill=tk.X)
        reason_field = ctk.CTkFrame(bar, fg_color="transparent")
        reason_field.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)
        ctk.CTkLabel(reason_field, text="Reason", anchor=tk.W).pack(fill=tk.X)
        self.day_off_reason = ctk.CTkEntry(
            reason_field, placeholder_text="Vacation / Sick Leave")
        self.day_off_reason.pack(fill=tk.X)
        ctk.CTkButton(bar, text="+ Add Range", width=100,
                      command=self._add_day_off).pack(side=tk.LEFT, padx=3)
        self.days_off_grid = DataGrid(
            tab, self.DAYS_OFF_COLUMNS, self._on_day_off_select,
            on_double_click=self._delete_day_off_from_grid)
        self.days_off_grid.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        ctk.CTkButton(
            tab, text="Delete Selected", width=120,
            command=self._delete_selected_day_off).pack(
                side=tk.BOTTOM, anchor=tk.W, padx=8, pady=(0, 8))
        self._selected_day_off_index = None
        self._render_days_off()

    def _on_day_off_select(self, item_id):
        self._selected_day_off_index = int(item_id)

    def _delete_day_off_from_grid(self, item_id):
        self._delete_day_off(int(item_id))

    def _delete_selected_day_off(self):
        if self._selected_day_off_index is None:
            return
        self._delete_day_off(self._selected_day_off_index)

    def _add_day_off(self):
        try:
            item = DaysOffRange(date.fromisoformat(self.day_off_start.get().strip()),
                                date.fromisoformat(self.day_off_end.get().strip()),
                                self.day_off_reason.get())
        except ValueError as error:
            self.fail(f"Invalid days-off range: {error}")
            return
        self.days_off.append(item)
        for entry in (self.day_off_start, self.day_off_end, self.day_off_reason):
            entry.delete(0, tk.END)
        self._render_days_off()

    def _render_days_off(self):
        self.days_off_grid.clear()
        for index, item in enumerate(self.days_off):
            self.days_off_grid.add_row(
                str(index),
                (item.start_date.isoformat(),
                 item.end_date.isoformat(),
                 item.reason or ""))

    def _delete_day_off(self, index):
        self.days_off.pop(index)
        self._render_days_off()

    TEAM_ASSIGN_COLUMNS = (
        (TEAM_NAME_LABEL, 200, 1, tk.W),
        ("Schedule Pattern", 150, 1, tk.W),
        ("Allocation / Split %", 130, 0, tk.CENTER),
    )

    def _build_teams(self):
        tab = self.tabs[ASSIGNED_TEAMS_LABEL]
        self.team_grid = DataGrid(
            tab, self.TEAM_ASSIGN_COLUMNS, self._on_team_select,
            on_double_click=self._toggle_team_assignment)
        self.team_grid.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # team_controls is the pending state this tab edits and
        # save_and_apply writes. It is seeded once from the resource: the
        # refresh used to rebuild it from the saved memberships on every
        # draw, which threw each Add or Remove straight back out (issue
        # #96).
        for team in self.repo.teams.values():
            ratio = (self.resource.team_memberships.get(team.id, 0)
                     if self.resource else 0)
            self.team_controls[team.id] = (
                _ControlValue(ratio > 0),
                _ControlValue(f"{ratio * 100:g}" if ratio > 0 else "100"))

        controls = ctk.CTkFrame(tab, fg_color="transparent")
        controls.pack(fill=tk.X, padx=8, pady=(0, 8))

        self._add_team_id = None
        self._team_name_to_id = {}
        self._add_team_menu = ctk.CTkOptionMenu(
            controls, values=[NO_TEAMS_TO_ADD_LABEL], width=180,
            command=self._on_add_team_selected)
        self._add_team_menu.pack(side=tk.LEFT, padx=(0, 4))
        self._add_split_entry = ctk.CTkEntry(
            controls, width=70, placeholder_text="100%")
        self._add_split_entry.insert(0, "100")
        self._add_split_entry.pack(side=tk.LEFT, padx=4)
        self._add_button = ctk.CTkButton(
            controls, text="Add", width=80, command=self._on_add_team,
            state="disabled")
        self._add_button.pack(side=tk.LEFT, padx=4)
        self._remove_button = ctk.CTkButton(
            controls, text="Remove", width=80, command=self._on_remove_team,
            state="disabled")
        self._remove_button.pack(side=tk.LEFT, padx=4)

        self._refresh_teams()

    def _on_team_select(self, team_id):
        self._selected_team_id = team_id
        self._update_team_controls()

    def _on_add_team_selected(self, team_name):
        self._add_team_id = self._team_name_to_id.get(team_name)

    def _team_control(self, team_id):
        """A team's pending (assigned, split) pair, defaulting to unassigned.

        A team created while this dialog is open is not in the store the
        constructor seeded, so it reads as unassigned until it is added.
        """
        return self.team_controls.setdefault(
            team_id, (_ControlValue(False), _ControlValue("100")))

    def _update_team_controls(self):
        unassigned = [team for team in self.repo.teams.values()
                      if not self._team_control(team.id)[0].get()]
        self._team_name_to_id = {team.name: team.id for team in unassigned}
        if unassigned:
            names = [team.name for team in unassigned]
            self._add_team_menu.configure(values=names)
            if self._add_team_id not in self._team_name_to_id.values():
                self._add_team_id = unassigned[0].id
            self._add_team_menu.set(next(
                team.name for team in unassigned
                if team.id == self._add_team_id))
            self._add_button.configure(state="normal")
        else:
            self._add_team_menu.configure(values=[NO_TEAMS_TO_ADD_LABEL])
            self._add_team_menu.set(NO_TEAMS_TO_ADD_LABEL)
            self._add_team_id = None
            self._add_button.configure(state="disabled")

        remove_state = "normal" if (self._selected_team_id and
            self._team_control(self._selected_team_id)[0].get()) \
            else "disabled"
        self._remove_button.configure(state=remove_state)

    def _refresh_teams(self):
        """
        Redraw the box from the pending assignments - assigned teams only.

        The unassigned teams live in the Add dropdown beside the box, not
        in it: a plan with many teams used to list every one of them here
        with the members checked, which is the chaos issue #96 describes.
        """
        self.team_grid.clear()
        for team in self.repo.teams.values():
            assigned, split = self._team_control(team.id)
            if not assigned.get():
                continue
            self.team_grid.add_row(
                team.id,
                (team.name,
                 _schedule_short(team.schedule_pattern),
                 f"{split.get().rstrip('%')}%"))
        self._update_team_controls()

    def _toggle_team_assignment(self, team_id):
        """
        Double-click an assigned row: re-ask its split.

        The box holds only assigned teams now, so there is nothing to
        toggle on - assigning goes through Add, unassigning through
        Remove or a split of 0 here.
        """
        control = self.team_controls.get(team_id)
        if control is None or not control[0].get():
            return
        _assigned, split = control
        value = simpledialog.askstring(
            "Edit Team Split",
            f"Allocation / Split % for {self.repo.teams[team_id].name}:",
            initialvalue=split.get(),
            parent=self)
        if value is None:
            return
        try:
            split_value = self._validate_split(value)
        except ValueError as error:
            self.fail(str(error))
            return
        self.team_controls[team_id] = (
            _ControlValue(split_value > 0), _ControlValue(f"{split_value:g}"))
        self._refresh_teams()

    def _on_add_team(self):
        team_id = self._add_team_id
        if not team_id:
            return
        if self._team_control(team_id)[0].get():
            return
        text = self._add_split_entry.get().strip().rstrip("%")
        try:
            split = self._validate_split(text)
        except ValueError as error:
            self.fail(str(error))
            return
        self.team_controls[team_id] = (
            _ControlValue(True), _ControlValue(f"{split:g}"))
        self._add_split_entry.delete(0, tk.END)
        self._add_split_entry.insert(0, "100")
        self._refresh_teams()

    def _on_remove_team(self):
        team_id = self._selected_team_id
        if not team_id:
            return
        if not self._team_control(team_id)[0].get():
            return
        split = self._team_control(team_id)[1]
        self.team_controls[team_id] = (
            _ControlValue(False), _ControlValue(split.get()))
        self._refresh_teams()

    def _build_tasks(self):
        tab = self.tabs["Assigned Tasks (Read-Only)"]
        ctk.CTkLabel(
            tab,
            text="Task assignment is managed via the Gantt / Task Scheduler view.",
            font=("Arial", 12, "bold")).pack(pady=(8, 4))
        self.task_grid = DataGrid(
            tab, self.TASK_COLUMNS, lambda _id: None)
        self.task_grid.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

    def _load_resource(self):
        _set_entry(self.name_entry, self.resource.name)
        self.type_menu.set(TYPE_LABELS[self.resource.resource_type])
        _set_entry(self.initials_entry, self.resource.initials)
        self._type_changed()
        _set_entry(self.role_entry, self.resource.role_type)
        self.schedule_menu.set(self.resource.schedule_pattern.value)
        self._set_daily(self.resource.daily_capacity_hours)
        self._set_capacity_value(self.resource.weekly_capacity_hours)
        _set_entry(self.rate_entry, f"{self.resource.cost_per_hour:g}")
        _set_entry(self.overtime_entry, f"{self.resource.overtime_rate:g}")
        _set_entry(self.use_cost_entry, f"{self.resource.cost_per_use:g}")
        self.accrue_menu.set(self.resource.accrue_at.value)

    def save_and_apply(self):
        kind = TYPE_VALUES[self.type_menu.get()]
        role = self.role_entry.get().strip() or "General"
        name = self.name_entry.get().strip()
        if not name and kind == ResourceType.GENERIC:
            name = self.repo.next_placeholder_name(role)
        if not name:
            self.fail("Resource Name is required for a named person.")
            return
        try:
            daily = self._daily_values()
            rate = _number(self.rate_entry, "Std. rate")
            overtime_rate = _number(self.overtime_entry, "Ovt. rate")
            cost_per_use = _number(self.use_cost_entry, "Cost per use")
            accrue_at = AccrueAt.read(self.accrue_menu.get())
            allocations = {}
            for team_id, (assigned, split) in self.team_controls.items():
                if assigned.get():
                    value = float(split.get().strip().rstrip("%"))
                    if value < 0:
                        raise ValueError("Team splits cannot be negative.")
                    allocations[team_id] = value / 100
        except ValueError as error:
            self.fail(str(error))
            return
        if self.resource:
            resource = self.resource
            resource.name = name
            resource.resource_type = kind
            resource.role_type = role
            resource.initials = self.initials_entry.get().strip()
            resource.schedule_pattern = SchedulePattern.read(self.schedule_menu.get())
            resource.set_daily_capacity(daily, preserve_pattern=True)
            resource.cost_per_hour = rate
            resource.overtime_rate = overtime_rate
            resource.cost_per_use = cost_per_use
            resource.accrue_at = accrue_at
            resource.days_off = list(self.days_off)
            resource.team_memberships = allocations
            logger.info("Updated resource %r (%s)", resource.name, resource.id)
        else:
            resource = Resource(
                id=self.repo.new_id("res"), name=name, resource_type=kind,
                role_type=role,
                initials=self.initials_entry.get().strip(),
                schedule_pattern=SchedulePattern.read(
                    self.schedule_menu.get()), daily_capacity_hours=daily,
                cost_per_hour=rate, overtime_rate=overtime_rate,
                cost_per_use=cost_per_use, accrue_at=accrue_at,
                team_memberships=allocations,
                days_off=list(self.days_off))
            self.repo.add_resource(resource)
        if self.on_apply:
            self.on_apply(resource.id)
        self.destroy()


class TeamEditorModal(BaseEditorModal):
    def __init__(self, master, repo, team=None, on_apply=None):
        self.repo = repo
        self.team = team
        self.allocations = {
            resource.id: resource.team_memberships.get(team.id, 0) * 100
            for resource in repo.resources.values()
            if team and resource.team_memberships.get(team.id, 0) > 0
        }
        self.member_split_vars = {}
        title = f"Team Editor: {team.name}" if team else "Create Team"
        super().__init__(master, title,
                         (GENERAL_SETTINGS_LABEL, "Team Members & Split Matrix",
                          "Assigned Tasks"), on_apply)
        self._build_general()
        self._build_members()
        self._build_tasks()
        if team:
            self._load_team()
        else:
            self._mode_changed()

    def _build_general(self):
        tab = self.tabs[GENERAL_SETTINGS_LABEL]
        tab.grid_columnconfigure(1, weight=1)
        self.name_entry = ctk.CTkEntry(tab)
        _field(tab, TEAM_NAME_LABEL, self.name_entry, 0)
        self.schedule_menu = ctk.CTkOptionMenu(
            tab, values=[pattern.value for pattern in SchedulePattern],
            command=lambda _value: self._update_team_summary())
        self.schedule_menu.set(SchedulePattern.STANDARD.value)
        _field(tab, "Default Team Schedule Pattern", self.schedule_menu, 1)
        self.mode = ctk.StringVar(value="Dynamic")
        mode_frame = ctk.CTkFrame(tab, fg_color="transparent")
        ctk.CTkRadioButton(
            mode_frame, text="Dynamic (Calculated from Assigned Members)",
            variable=self.mode, value="Dynamic", command=self._mode_changed).pack(
                anchor=tk.W, pady=2)
        ctk.CTkRadioButton(
            mode_frame, text="Fixed Team Capacity (Manual Override)",
            variable=self.mode, value="Fixed", command=self._mode_changed).pack(
                anchor=tk.W, pady=2)
        _field(tab, "Capacity Calculation Mode", mode_frame, 2)
        fixed_frame = ctk.CTkFrame(tab, fg_color="transparent")
        self.fixed_unit = ctk.CTkSegmentedButton(
            fixed_frame, values=list(CAPACITY_UNITS),
            command=lambda _value: self._update_team_summary())
        self.fixed_unit.set(WEEKLY_HOURS_LABEL)
        self.fixed_unit.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.fixed_entry = ctk.CTkEntry(fixed_frame, width=90)
        self.fixed_entry.pack(side=tk.RIGHT, padx=(8, 0))
        self.fixed_entry.bind("<KeyRelease>",
                              lambda _event: self._update_team_summary())
        _field(tab, "Fixed Capacity", fixed_frame, 3)

    def _mode_changed(self):
        state = "normal" if self.mode.get() == "Fixed" else "disabled"
        self.fixed_entry.configure(state=state)
        self.fixed_unit.configure(state=state)
        if hasattr(self, "team_capacity_summary"):
            self._update_team_summary()

    MEMBER_COLUMNS = (
        ("#", 40, 0, tk.CENTER),
        ("Member Name", 150, 1, tk.W),
        ("Type", 75, 0, tk.W),
        ("Role", 100, 1, tk.W),
        ("Schedule", 110, 0, tk.W),
        ("Member Capacity", 130, 0, tk.W),
        ("Team Split %", 80, 0, tk.CENTER),
        ("Status", 90, 0, tk.CENTER),
    )

    def _build_members(self):
        tab = self.tabs["Team Members & Split Matrix"]
        add_bar = ctk.CTkFrame(tab, fg_color="transparent")
        add_bar.pack(fill=tk.X, padx=8, pady=8)
        self.member_menu = ctk.CTkOptionMenu(
            add_bar, values=[SELECT_RESOURCE_TO_ADD_LABEL])
        self.member_menu.set(SELECT_RESOURCE_TO_ADD_LABEL)
        self.member_menu.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.add_split_entry = ctk.CTkEntry(
            add_bar, width=90, placeholder_text="Split %")
        self.add_split_entry.insert(0, "100")
        self.add_split_entry.pack(side=tk.LEFT, padx=6)
        ctk.CTkButton(add_bar, text="+ Add to Team", width=110,
                      command=self._add_member).pack(side=tk.LEFT, padx=(6, 0))
        self.member_grid = DataGrid(
            tab, self.MEMBER_COLUMNS, self._on_member_select,
            on_double_click=self._edit_member_split)
        self.member_grid.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))
        action_bar = ctk.CTkFrame(tab, fg_color="transparent")
        action_bar.pack(fill=tk.X, padx=8, pady=(0, 0))
        self.remove_member_button = ctk.CTkButton(
            action_bar, text="Remove Selected", width=120,
            command=self._remove_selected_member, state="disabled")
        self.remove_member_button.pack(side=tk.LEFT)
        self.team_capacity_summary = ctk.CTkLabel(
            tab, text="", anchor=tk.W, justify=tk.LEFT)
        self.team_capacity_summary.pack(fill=tk.X, padx=12, pady=(0, 8))
        self._refresh_members()

    def _on_member_select(self, resource_id):
        self._selected_member_id = resource_id
        if getattr(self, "remove_member_button", None):
            self.remove_member_button.configure(
                state="normal" if resource_id else "disabled")

    def _available_member_names(self):
        return [resource.name for resource in self.repo.resources.values()
                if resource.id not in self.allocations]

    def _resource_for_name(self, name):
        return next((resource for resource in self.repo.resources.values()
                     if resource.name == name), None)

    def _add_member(self):
        resource = self._resource_for_name(self.member_menu.get())
        if not resource:
            self.fail("Select a resource to add.")
            return
        try:
            split = _number(self.add_split_entry, "Split percentage", 100)
        except ValueError as error:
            self.fail(str(error))
            return
        self.allocations[resource.id] = split
        self._refresh_members()

    def _remove_member(self, resource_id):
        self.allocations.pop(resource_id, None)
        self._refresh_members()

    def _remove_selected_member(self):
        selected = getattr(self, "_selected_member_id", None)
        if selected:
            self._remove_member(selected)

    def _edit_member_split(self, resource_id):
        current = self.allocations.get(resource_id, 0)
        resource = self.repo.resources.get(resource_id)
        if not resource:
            return
        value = simpledialog.askstring(
            "Edit Split %",
            f"Enter team split percentage for {resource.name}:",
            initialvalue=f"{current:g}",
            parent=self)
        if value is None:
            return
        try:
            split = self._validate_split(value)
        except ValueError as error:
            self.fail(str(error))
            return
        self.allocations[resource_id] = split
        self._refresh_members()

    def _paint_member_row(self, resource_id, split):
        """Keep the old signature for any external callers."""
        widgets = getattr(self, "member_row_widgets", {}).get(resource_id)
        if not widgets:
            return
        resource = self.repo.resources.get(resource_id)
        current_team_id = self.team.id if self.team else None
        other_total = sum(
            ratio for team_id, ratio in (resource.team_memberships or {}).items()
            if team_id != current_team_id
        ) if resource else 0.0
        total_percentage = (other_total + split / 100.0) * 100.0
        status, _fill, border = allocation_status(total_percentage)
        widgets["entry"]._allocation_status = status
        widgets["entry"]._border_color = border

    def _refresh_members(self):
        self.member_grid.clear()
        self._selected_member_id = None
        if getattr(self, "remove_member_button", None):
            self.remove_member_button.configure(state="disabled")
        available = self._available_member_names()
        self.member_menu.configure(
            values=available or [SELECT_RESOURCE_TO_ADD_LABEL])
        self.member_menu.set(
            available[0] if available else SELECT_RESOURCE_TO_ADD_LABEL)
        self.member_split_vars = {}
        self.member_row_widgets = {}
        current_team_id = self.team.id if self.team else None
        for index, (resource_id, split) in enumerate(
                self.allocations.items(), start=1):
            resource = self.repo.resources.get(resource_id)
            if not resource:
                continue
            other_total = sum(
                ratio for team_id, ratio in (resource.team_memberships or {}).items()
                if team_id != current_team_id
            )
            total_percentage = (other_total + split / 100.0) * 100.0
            status, _fill, border = allocation_status(total_percentage)
            capacity = (f"{resource.weekly_capacity_hours:g}h/wk "
                        f"({resource.fte:.2f} FTE)")
            values = (
                str(index),
                resource.name,
                resource.resource_type.value.upper(),
                resource.role_type,
                _schedule_short(resource.schedule_pattern),
                capacity,
                f"{split:g}%",
                status,
            )
            tag = _allocation_tag(total_percentage)
            self.member_grid.add_row(resource_id, values, tags=(tag,))
            self.member_split_vars[resource_id] = _MemberSplitVar(
                self, resource_id)
            fake_entry = _MemberEntryFake()
            fake_entry._allocation_status = status
            fake_entry._border_color = border
            self.member_row_widgets[resource_id] = {
                "entry": fake_entry, "labels": []}
            self._paint_member_row(resource_id, split)
        self._update_team_summary()

    def _calculated_daily(self):
        return {
            day: sum(self.repo.resources[resource_id].daily_capacity_hours[day]
                     * split / 100
                     for resource_id, split in self.allocations.items()
                     if resource_id in self.repo.resources)
            for day in DAYS
        }

    def _update_team_summary(self):
        label = "Aggregated Daily Capacity"
        if self.mode.get() == "Fixed":
            try:
                value = _number(self.fixed_entry, "Fixed capacity")
                daily = capacity_from_entry(
                    SchedulePattern.read(self.schedule_menu.get()), value,
                    self.fixed_unit.get())
            except ValueError:
                daily = dict.fromkeys(DAYS, 0.0)
            label = "Fixed Daily Capacity"
        else:
            daily = self._calculated_daily()
        weekly = sum(daily.values())
        self.team_capacity_summary.configure(
            text=(f"{label}: " + " | ".join(
                f"{day_label}: {daily[day]:g}h"
                for day, day_label in zip(DAYS, DAY_LABELS)) +
                f"\nTotal Weekly Team Capacity: "
                f"{weekly / FTE_WEEKLY_HOURS:.2f} FTE ({weekly:g} hours/week)"))

    def _build_tasks(self):
        tab = self.tabs["Assigned Tasks"]
        ctk.CTkLabel(
            tab,
            text="Task allocation to teams is managed via the Gantt / Task Scheduler view.",
            font=("Arial", 12, "bold")).pack(pady=(8, 4))
        self.task_grid = DataGrid(
            tab, self.TASK_COLUMNS, lambda _id: None)
        self.task_grid.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

    def _load_team(self):
        _set_entry(self.name_entry, self.team.name)
        self.schedule_menu.set(self.team.schedule_pattern.value)
        self.mode.set("Fixed" if self.team.is_fixed_capacity else "Dynamic")
        self.fixed_unit.set(WEEKLY_HOURS_LABEL)
        self.fixed_entry.configure(state="normal")
        _set_entry(self.fixed_entry, f"{self.team.fixed_hours:g}")
        self._mode_changed()

    def save_and_apply(self):
        name = self.name_entry.get().strip()
        if not name:
            self.fail("Team Name is required.")
            return
        pattern = SchedulePattern.read(self.schedule_menu.get())
        fixed = self.mode.get() == "Fixed"
        try:
            value = _number(self.fixed_entry, "Fixed capacity") if fixed else 0
            daily = capacity_from_entry(pattern, value, self.fixed_unit.get())
        except ValueError as error:
            self.fail(str(error))
            return
        if self.team:
            team = self.team
            team.name = name
            team.schedule_pattern = pattern
            team.is_fixed_capacity = fixed
            team.fixed_daily_hours = daily
            team.fixed_hours = sum(daily.values())
            logger.info("Updated resource team %r (%s)", team.name, team.id)
        else:
            team = TeamPool(id=self.repo.new_id("team"), name=name,
                            schedule_pattern=pattern, is_fixed_capacity=fixed,
                            fixed_daily_hours=daily)
            self.repo.add_team(team)
        for resource in self.repo.resources.values():
            split = self.allocations.get(resource.id, 0)
            if split:
                resource.team_memberships[team.id] = split / 100
            else:
                resource.team_memberships.pop(team.id, None)
        if self.on_apply:
            self.on_apply(team.id)
        self.destroy()


class MaterialEditorModal(BaseEditorModal):
    """
    The material editor: units and a per-unit rate, no calendar.

    A material is used up rather than worked, so the resource editor's
    whole other half does not exist here - there is no capacity, no
    schedule pattern, no overtime and no days off to fill in. The one
    tab carries MS Project's material fields: the Material Label is the
    unit the quantity is counted in, the Standard Rate is the cost of
    one of those units, and Accrue At decides when an assignment's cost
    lands on the task's budget.
    """

    WINDOW_GEOMETRY = "620x520"

    def __init__(self, master, repo, material=None, on_apply=None):
        self.repo = repo
        self.material = material
        title = (f"Material Editor: {material.name}" if material
                 else "Create Material")
        super().__init__(master, title, ("General",), on_apply)
        self._build_general()
        if material:
            self._load_material()

    def _build_general(self):
        tab = self.tabs["General"]
        tab.grid_columnconfigure(1, weight=1)
        self.name_entry = ctk.CTkEntry(tab)
        _field(tab, RESOURCE_NAME_LABEL, self.name_entry, 0)
        type_box = ctk.CTkOptionMenu(tab, values=["Material"], state="disabled")
        type_box.set("Material")
        _field(tab, "Type", type_box, 1)
        self.label_entry = ctk.CTkEntry(
            tab, placeholder_text="e.g. Bags, Tons, Gallons")
        _field(tab, "Material Label", self.label_entry, 2)
        self.initials_entry = ctk.CTkEntry(
            tab, placeholder_text="e.g. CONC")
        _field(tab, "Initials", self.initials_entry, 3)
        self.group_entry = ctk.CTkEntry(
            tab, placeholder_text="e.g. Building Supplies")
        _field(tab, "Group", self.group_entry, 4)
        self.rate_entry = ctk.CTkEntry(
            tab, placeholder_text="Cost per unit, e.g. 3.50")
        _field(tab, "Standard Rate ($)", self.rate_entry, 5)
        self.accrue_menu = ctk.CTkOptionMenu(
            tab, values=[mode.value for mode in AccrueAt])
        self.accrue_menu.set(AccrueAt.PRORATED.value)
        _field(tab, ACCRUE_AT_LABEL, self.accrue_menu, 6)
        self.code_entry = ctk.CTkEntry(
            tab, placeholder_text="Accounting / inventory code")
        _field(tab, "Code", self.code_entry, 7)
        ctk.CTkLabel(
            tab, justify=tk.LEFT, anchor=tk.W, wraplength=380,
            text_color=theme.now(theme.MUTED_TEXT),
            text=("Materials are consumables: they have no working "
                  "hours, schedule or calendar, so capacity, overtime "
                  "and days off do not apply.")).grid(
                      row=8, column=0, columnspan=2, padx=12,
                      pady=(12, 6), sticky="w")

    def _load_material(self):
        _set_entry(self.name_entry, self.material.name)
        _set_entry(self.label_entry, self.material.material_label)
        _set_entry(self.initials_entry, self.material.initials)
        _set_entry(self.group_entry, self.material.group)
        _set_entry(self.rate_entry, f"{self.material.cost_per_unit:g}")
        self.accrue_menu.set(self.material.accrue_at.value)
        _set_entry(self.code_entry, self.material.code)

    def save_and_apply(self):
        name = self.name_entry.get().strip()
        if not name:
            self.fail("Resource Name is required.")
            return
        try:
            rate = _number(self.rate_entry, "Standard rate")
        except ValueError as error:
            self.fail(str(error))
            return
        fields = {
            'name': name,
            'material_label': self.label_entry.get(),
            'initials': self.initials_entry.get(),
            'group': self.group_entry.get(),
            'cost_per_unit': rate,
            'accrue_at': AccrueAt.read(self.accrue_menu.get()),
            'code': self.code_entry.get()}
        if self.material:
            material = self.material
            for key, value in fields.items():
                setattr(material, key, value)
            material.__post_init__()
            logger.info("Updated material %r (%s)", material.name,
                        material.id)
        else:
            material = MaterialResource(id=self.repo.new_id("mat"),
                                        **fields)
            self.repo.add_material(material)
        if self.on_apply:
            self.on_apply(material.id)
        self.destroy()


class CostEditorModal(BaseEditorModal):
    """
    The cost resource editor: a name and bookkeeping, and no rate at all.

    A cost resource is a fixed expense whose amount is entered on each
    assignment - the same "Flight" is $300 on one task and $800 on the
    next - so the sheet row has no Standard Rate, Units or calendar to
    offer. What is left is MS Project's identity fields plus Accrue At,
    which says when the assignment's amount lands on the task's budget.
    """

    WINDOW_GEOMETRY = "620x480"

    def __init__(self, master, repo, cost=None, on_apply=None):
        self.repo = repo
        self.cost = cost
        title = (f"Cost Resource Editor: {cost.name}" if cost
                 else "Create Cost Resource")
        super().__init__(master, title, ("General",), on_apply)
        self._build_general()
        if cost:
            self._load_cost()

    def _build_general(self):
        tab = self.tabs["General"]
        tab.grid_columnconfigure(1, weight=1)
        self.name_entry = ctk.CTkEntry(tab)
        _field(tab, RESOURCE_NAME_LABEL, self.name_entry, 0)
        type_box = ctk.CTkOptionMenu(tab, values=["Cost"], state="disabled")
        type_box.set("Cost")
        _field(tab, "Type", type_box, 1)
        self.initials_entry = ctk.CTkEntry(
            tab, placeholder_text="e.g. FLT")
        _field(tab, "Initials", self.initials_entry, 2)
        self.group_entry = ctk.CTkEntry(
            tab, placeholder_text="e.g. Travel, Fees")
        _field(tab, "Group", self.group_entry, 3)
        self.accrue_menu = ctk.CTkOptionMenu(
            tab, values=[mode.value for mode in AccrueAt])
        self.accrue_menu.set(AccrueAt.PRORATED.value)
        _field(tab, ACCRUE_AT_LABEL, self.accrue_menu, 4)
        self.code_entry = ctk.CTkEntry(
            tab, placeholder_text="Accounting code")
        _field(tab, "Code", self.code_entry, 5)
        ctk.CTkLabel(
            tab, justify=tk.LEFT, anchor=tk.W, wraplength=380,
            text_color=theme.now(theme.MUTED_TEXT),
            text=("Cost resources are fixed expenditures: the amount is "
                  "entered on each task assignment, so there is no rate, "
                  "units or capacity to set here.")).grid(
                      row=6, column=0, columnspan=2, padx=12,
                      pady=(12, 6), sticky="w")

    def _load_cost(self):
        _set_entry(self.name_entry, self.cost.name)
        _set_entry(self.initials_entry, self.cost.initials)
        _set_entry(self.group_entry, self.cost.group)
        self.accrue_menu.set(self.cost.accrue_at.value)
        _set_entry(self.code_entry, self.cost.code)

    def save_and_apply(self):
        name = self.name_entry.get().strip()
        if not name:
            self.fail("Resource Name is required.")
            return
        fields = {
            'name': name,
            'initials': self.initials_entry.get(),
            'group': self.group_entry.get(),
            'accrue_at': AccrueAt.read(self.accrue_menu.get()),
            'code': self.code_entry.get()}
        if self.cost:
            cost = self.cost
            for key, value in fields.items():
                setattr(cost, key, value)
            cost.__post_init__()
            logger.info("Updated cost resource %r (%s)", cost.name, cost.id)
        else:
            cost = CostResource(id=self.repo.new_id("cost"), **fields)
            self.repo.add_cost(cost)
        if self.on_apply:
            self.on_apply(cost.id)
        self.destroy()


class ResourceSettingsWindow(ctk.CTkToplevel):
    WINDOW_GEOMETRY = "1250x760"
    RESOURCE_COLUMNS = (
        ("#", 45, 0, tk.CENTER),
        ("Type", 85, 1, tk.W),
        (RESOURCE_NAME_LABEL, 160, 3, tk.W),
        ("Role / Skill", 120, 2, tk.W),
        ("Schedule", 110, 2, tk.W),
        ("Capacity", 90, 1, tk.W),
        ("Std. Rate", 80, 1, tk.W),
        ("Ovt. Rate", 80, 1, tk.W),
        ("Total Allocation", 110, 1, tk.W),
        (ASSIGNED_TEAMS_LABEL, 150, 2, tk.W),
        ("Days Off Active", 130, 2, tk.W),
    )
    TEAM_COLUMNS = (
        ("#", 45, 0, tk.CENTER),
        (TEAM_NAME_LABEL, 210, 3, tk.W),
        ("Schedule Pattern", 150, 2, tk.W),
        ("Capacity Mode", 155, 2, tk.W),
        ("Total Capacity", 155, 2, tk.W),
        ("Member Count", 100, 1, tk.W),
        ("Daily Summary", 150, 2, tk.W),
    )
    MATERIAL_COLUMNS = (
        ("#", 45, 0, tk.CENTER),
        ("Material Name", 190, 3, tk.W),
        ("Material Label", 110, 1, tk.W),
        ("Initials", 70, 0, tk.W),
        ("Group", 150, 2, tk.W),
        ("Std. Rate", 90, 1, tk.W),
        (ACCRUE_AT_LABEL, 95, 1, tk.W),
        ("Code", 110, 1, tk.W),
    )
    COST_COLUMNS = (
        ("#", 45, 0, tk.CENTER),
        ("Cost Resource Name", 220, 3, tk.W),
        ("Initials", 70, 0, tk.W),
        ("Group", 170, 2, tk.W),
        (ACCRUE_AT_LABEL, 95, 1, tk.W),
        ("Code", 110, 1, tk.W),
    )


    def __init__(self, master, repo, active_project_ids=None,
                 on_save: Optional[Callable] = None,
                 on_changed: Optional[Callable] = None,
                 theme_controller=None, **kwargs):
        super().__init__(master, **kwargs)
        self.repo = repo
        self._theme_controller = theme_controller
        self.active_project_ids = list(active_project_ids or [])
        self.on_save = on_save
        #: Fired on every pool change - apply or delete - so the views
        #: behind the window redraw now rather than waiting for a view
        #: switch or a Save (issue #125). on_save still means "write the
        #: file"; this one means "the pool moved".
        self.on_changed = on_changed
        self.selected_resource_id = None
        self.selected_team_id = None
        self.selected_material_id = None
        self.selected_cost_id = None
        self.resource_rows = []
        self.team_rows = []
        self.material_rows = []
        self.cost_rows = []
        self.clipboard = None
        self.title("Resource Information")
        self.geometry(self.WINDOW_GEOMETRY)
        self.minsize(1050, 620)
        self.transient(master.winfo_toplevel())
        self.bind("<Escape>", lambda _event: self.destroy())
        self._bind_shortcuts()
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)
        self.tab_resources = self.tabview.add("Resources")
        self.tab_teams = self.tabview.add("Teams")
        self.tab_materials = self.tabview.add("Material")
        self.tab_costs = self.tabview.add("Cost")
        self._build_resources_tab()
        self._build_teams_tab()
        self._build_materials_tab()
        self._build_costs_tab()
        self._refresh_resources()
        self._refresh_teams()
        self._refresh_materials()
        self._refresh_costs()
        logger.info("Opened Resource Information with %d resources, %d teams, "
                    "%d materials and %d cost resources",
                    len(repo.resources), len(repo.teams), len(repo.materials),
                    len(repo.costs))

        # Follow theme changes. The DataGrid's field background comes from the
        # global ttk style, which the application re-colours; its row banding
        # is per-instance tag colours, which only re-running _configure_style
        # updates - so the two grids are re-tagged here. Owned by the window,
        # so the subscription is dropped when it closes.
        if self._theme_controller is not None:
            self._theme_controller.subscribe(self._apply_theme, owner=self)

        grab_when_visible(self)

    def _apply_theme(self, _mode=None, _appearance=None):
        """Re-tag the grids so their rows follow a theme change."""
        for grid in (getattr(self, 'resource_grid', None),
                     getattr(self, 'team_grid', None),
                     getattr(self, 'material_grid', None),
                     getattr(self, 'cost_grid', None)):
            if grid is None:
                continue
            try:
                grid._configure_style()
            except tk.TclError:
                logger.debug("A resource grid has gone; not re-tagging it")

    def _build_resources_tab(self):
        footer = self._footer(
            self.tab_resources, "Create New Resource",
            self._create_resource, self._edit_resource, self._delete_resource,
            "resource")
        self.resource_footer = footer
        filters = ctk.CTkFrame(self.tab_resources, fg_color="transparent")
        filters.pack(fill=tk.X, padx=6, pady=(6, 4))
        ctk.CTkLabel(filters, text=SEARCH_FILTER_LABEL).pack(side=tk.LEFT)
        self.resource_search = ctk.StringVar(value="")
        ctk.CTkEntry(filters, textvariable=self.resource_search,
                     placeholder_text="Search resource name or role...").pack(
                         side=tk.LEFT, fill=tk.X, expand=True, padx=8)
        ctk.CTkLabel(filters, text="FILTER TYPE:").pack(side=tk.LEFT)
        self.resource_type_filter = ctk.CTkOptionMenu(
            filters, values=["All Types", "Named", "Generic"],
            command=lambda _value: self._refresh_resources(), width=120)
        self.resource_type_filter.set("All Types")
        self.resource_type_filter.pack(side=tk.LEFT, padx=(8, 0))
        self.resource_search.trace_add(
            "write", lambda *_args: self._refresh_resources())
        self.resource_grid = DataGrid(
            self.tab_resources, self.RESOURCE_COLUMNS,
            self._select_resource, on_double_click=self._edit_resource,
            border_width=1)
        self.resource_grid.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))

    def _build_teams_tab(self):
        footer = self._footer(
            self.tab_teams, "Create New Team", self._create_team,
            self._edit_team, self._delete_team, "team")
        self.team_footer = footer
        filters = ctk.CTkFrame(self.tab_teams, fg_color="transparent")
        filters.pack(fill=tk.X, padx=6, pady=(6, 4))
        ctk.CTkLabel(filters, text=SEARCH_FILTER_LABEL).pack(side=tk.LEFT)
        self.team_search = ctk.StringVar(value="")
        ctk.CTkEntry(filters, textvariable=self.team_search,
                     placeholder_text="Search team name...").pack(
                         side=tk.LEFT, fill=tk.X, expand=True, padx=8)
        self.team_search.trace_add("write", lambda *_args: self._refresh_teams())
        self.team_grid = DataGrid(
            self.tab_teams, self.TEAM_COLUMNS, self._select_team,
            on_double_click=self._edit_team, border_width=1)
        self.team_grid.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))

    def _build_materials_tab(self):
        footer = self._footer(
            self.tab_materials, "Create New Material", self._create_material,
            self._edit_material, self._delete_material, "material")
        self.material_footer = footer
        filters = ctk.CTkFrame(self.tab_materials, fg_color="transparent")
        filters.pack(fill=tk.X, padx=6, pady=(6, 4))
        ctk.CTkLabel(filters, text=SEARCH_FILTER_LABEL).pack(side=tk.LEFT)
        self.material_search = ctk.StringVar(value="")
        ctk.CTkEntry(
            filters, textvariable=self.material_search,
            placeholder_text="Search material name, label or group...").pack(
                side=tk.LEFT, fill=tk.X, expand=True, padx=8)
        self.material_search.trace_add(
            "write", lambda *_args: self._refresh_materials())
        self.material_grid = DataGrid(
            self.tab_materials, self.MATERIAL_COLUMNS, self._select_material,
            on_double_click=self._edit_material, border_width=1)
        self.material_grid.pack(fill=tk.BOTH, expand=True, padx=6,
                                pady=(0, 6))

    def _build_costs_tab(self):
        footer = self._footer(
            self.tab_costs, "Create New Cost Resource", self._create_cost,
            self._edit_cost, self._delete_cost, "cost")
        self.cost_footer = footer
        filters = ctk.CTkFrame(self.tab_costs, fg_color="transparent")
        filters.pack(fill=tk.X, padx=6, pady=(6, 4))
        ctk.CTkLabel(filters, text=SEARCH_FILTER_LABEL).pack(side=tk.LEFT)
        self.cost_search = ctk.StringVar(value="")
        ctk.CTkEntry(
            filters, textvariable=self.cost_search,
            placeholder_text="Search cost resource name or group...").pack(
                side=tk.LEFT, fill=tk.X, expand=True, padx=8)
        self.cost_search.trace_add(
            "write", lambda *_args: self._refresh_costs())
        self.cost_grid = DataGrid(
            self.tab_costs, self.COST_COLUMNS, self._select_cost,
            on_double_click=self._edit_cost, border_width=1)
        self.cost_grid.pack(fill=tk.BOTH, expand=True, padx=6,
                            pady=(0, 6))

    def _footer(self, tab, create_text, create, edit, delete, prefix):
        footer = ctk.CTkFrame(tab)
        footer.pack(side=tk.BOTTOM, fill=tk.X, padx=6, pady=6)
        ctk.CTkButton(footer, text=create_text, command=create).pack(
            side=tk.LEFT, padx=6, pady=6)
        edit_button = ctk.CTkButton(
            footer, text="Edit Selected", command=edit, state="disabled")
        edit_button.pack(side=tk.LEFT, padx=6, pady=6)
        copy_button = ctk.CTkButton(
            footer, text="Copy Selected", command=self._copy_selected,
            state="disabled")
        copy_button.pack(side=tk.LEFT, padx=6, pady=6)
        paste_button = ctk.CTkButton(
            footer, text="Paste", command=self._paste, state="disabled")
        paste_button.pack(side=tk.LEFT, padx=6, pady=6)
        delete_button = ctk.CTkButton(
            footer, text="Delete Selected", command=delete, state="disabled",
            fg_color="#e74c3c", hover_color="#c0392b")
        delete_button.pack(side=tk.LEFT, padx=6, pady=6)
        ctk.CTkButton(footer, text="Close", command=self.destroy).pack(
            side=tk.RIGHT, padx=6, pady=6)
        ctk.CTkButton(footer, text="Save Changes",
                      command=self._save_changes).pack(
                          side=tk.RIGHT, padx=6, pady=6)
        setattr(self, f"{prefix}_edit_button", edit_button)
        setattr(self, f"{prefix}_copy_button", copy_button)
        setattr(self, f"{prefix}_paste_button", paste_button)
        setattr(self, f"{prefix}_delete_button", delete_button)
        return footer

    def _save_changes(self):
        logger.info("Saving resource settings changes")
        if self.on_save:
            self.on_save()

    def _resource_days_off(self, resource):
        if not resource.days_off:
            return "None"
        return ", ".join(
            f"{item.start_date.isoformat()}–{item.end_date.isoformat()}"
            for item in resource.days_off)

    def _refresh_resources(self, select_id=None):
        self.resource_grid.clear()
        query = self.resource_search.get().strip().lower()
        type_filter = self.resource_type_filter.get()
        resources = self._filtered_resources(query, type_filter)
        self.resource_rows = [item.id for item in resources]
        for index, resource in enumerate(resources, start=1):
            row, tag = self._resource_grid_row(index, resource)
            self.resource_grid.add_row(resource.id, row, tags=(tag,))
        self._select_resource(select_id if select_id in self.resource_rows else None)

    def _filtered_resources(self, query: str, type_filter: str):
        """Resources passing the current search text and type filter."""
        resources = []
        for resource in self.repo.resources.values():
            if query and query not in resource.name.lower() and query not in resource.role_type.lower():
                continue
            if type_filter == "Named" and resource.resource_type != ResourceType.NAMED:
                continue
            if type_filter == "Generic" and resource.resource_type != ResourceType.GENERIC:
                continue
            resources.append(resource)
        return resources

    def _resource_grid_row(self, index: int, resource):
        """One resource's display row and allocation tag."""
        teams = ", ".join(self.repo.teams[team_id].name
                          for team_id in resource.team_memberships
                          if team_id in self.repo.teams) or "None"
        allocation = sum(resource.team_memberships.values())
        allocated_fte = allocation * resource.fte
        percentage = (allocated_fte / resource.fte * 100
                      if resource.fte else 0.0)
        over = percentage > 100
        total_text = (f"{allocated_fte:.2f} FTE"
                      if not over
                      else f"{allocated_fte:.2f} FTE (Over)")
        tag = _allocation_tag(percentage)
        row = (str(index),
               (f"[{resource.resource_type.value.upper()}]",
                "#27ae60" if resource.resource_type == ResourceType.NAMED
                else "#e67e22"),
               resource.name,
               resource.role_type,
               _schedule_short(resource.schedule_pattern),
               f"{resource.fte:.2f} FTE",
               f"${resource.cost_per_hour:g}/hr",
               f"${resource.overtime_rate:g}/hr",
               total_text,
               teams,
               self._resource_days_off(resource))
        return row, tag

    def _refresh_teams(self, select_id=None):
        self.team_grid.clear()
        query = self.team_search.get().strip().lower()
        teams = [team for team in self.repo.teams.values()
                 if not query or query in team.name.lower()]
        resources = list(self.repo.resources.values())
        self.team_rows = [item.id for item in teams]
        for index, team in enumerate(teams, start=1):
            daily = team.calculate_daily_capacity(resources)
            weekly = sum(daily.values())
            members = sum(resource.team_memberships.get(team.id, 0) > 0
                          for resource in resources)
            team_over = any(
                (sum(resource.team_memberships.values()) * resource.fte)
                > resource.fte
                for resource in resources
                if resource.team_memberships.get(team.id, 0) > 0)
            self.team_grid.add_row(team.id, (
                str(index), team.name, _schedule_short(team.schedule_pattern),
                "Fixed Capacity" if team.is_fixed_capacity else "Member-Calculated",
                f"{weekly / FTE_WEEKLY_HOURS:.2f} FTE ({weekly:g}h/wk)",
                f"{members} Member" + ("s" if members != 1 else ""),
                _daily_summary(daily)),
                tags=("overallocated",) if team_over else ())
        self._select_team(select_id if select_id in self.team_rows else None)

    def _refresh_materials(self, select_id=None):
        self.material_grid.clear()
        query = self.material_search.get().strip().lower()
        materials = [
            material for material in self.repo.materials.values()
            if not query or query in material.name.lower()
            or query in material.material_label.lower()
            or query in material.group.lower()]
        self.material_rows = [item.id for item in materials]
        for index, material in enumerate(materials, start=1):
            self.material_grid.add_row(
                material.id,
                (str(index), material.name, material.material_label,
                 material.initials, material.group,
                 f"${material.cost_per_unit:g}",
                 material.accrue_at.value, material.code))
        self._select_material(
            select_id if select_id in self.material_rows else None)

    def _refresh_costs(self, select_id=None):
        self.cost_grid.clear()
        query = self.cost_search.get().strip().lower()
        costs = [
            cost for cost in self.repo.costs.values()
            if not query or query in cost.name.lower()
            or query in cost.group.lower()]
        self.cost_rows = [item.id for item in costs]
        for index, cost in enumerate(costs, start=1):
            self.cost_grid.add_row(
                cost.id,
                (str(index), cost.name, cost.initials, cost.group,
                 cost.accrue_at.value, cost.code))
        self._select_cost(
            select_id if select_id in self.cost_rows else None)

    def _select_resource(self, resource_id):
        self.selected_resource_id = resource_id
        state = "normal" if resource_id else "disabled"
        self.resource_edit_button.configure(state=state)
        self.resource_delete_button.configure(state=state)
        if resource_id and self.resource_grid.selected_id != resource_id:
            self.resource_grid.select(resource_id, notify=False)
        self._refresh_button_states()

    def _select_team(self, team_id):
        self.selected_team_id = team_id
        state = "normal" if team_id else "disabled"
        self.team_edit_button.configure(state=state)
        self.team_delete_button.configure(state=state)
        if team_id and self.team_grid.selected_id != team_id:
            self.team_grid.select(team_id, notify=False)
        self._refresh_button_states()

    def _select_material(self, material_id):
        self.selected_material_id = material_id
        state = "normal" if material_id else "disabled"
        self.material_edit_button.configure(state=state)
        self.material_delete_button.configure(state=state)
        if material_id and self.material_grid.selected_id != material_id:
            self.material_grid.select(material_id, notify=False)
        self._refresh_button_states()

    def _select_cost(self, cost_id):
        self.selected_cost_id = cost_id
        state = "normal" if cost_id else "disabled"
        self.cost_edit_button.configure(state=state)
        self.cost_delete_button.configure(state=state)
        if cost_id and self.cost_grid.selected_id != cost_id:
            self.cost_grid.select(cost_id, notify=False)
        self._refresh_button_states()

    def _create_resource(self):
        self.resource_editor = ResourceEditorModal(
            self, self.repo, on_apply=self._resource_applied)

    def _edit_resource(self, resource_id=None):
        if resource_id:
            self._select_resource(resource_id)
        if self.selected_resource_id:
            self.resource_editor = ResourceEditorModal(
                self, self.repo, self.repo.resources[self.selected_resource_id],
                self._resource_applied)

    def _pool_changed(self):
        """
        Tell the app the pool moved so its views redraw (issue #125).

        A change here used to reach the Resource Planning view only when
        the window's Save ran or the reader switched away and back; the
        pool editor writes the repository itself, so the views hear
        about each apply and delete as it happens.
        """
        if self.on_changed:
            try:
                self.on_changed()
            except Exception:
                logger.exception("The on_changed callback failed")

    def _resource_applied(self, resource_id):
        self._refresh_resources(resource_id)
        self._refresh_teams()
        self._pool_changed()

    def _delete_resource(self):
        if not self.selected_resource_id:
            return
        resource = self.repo.resources[self.selected_resource_id]
        if messagebox.askyesno("Delete Resource",
                               f"Delete {resource.name} from the resource pool?"):
            self.repo.remove_resource(resource.id)
            self._refresh_resources()
            self._refresh_teams()
            self._pool_changed()

    def _create_team(self):
        self.team_editor = TeamEditorModal(
            self, self.repo, on_apply=self._team_applied)

    def _edit_team(self, team_id=None):
        if team_id:
            self._select_team(team_id)
        if self.selected_team_id:
            self.team_editor = TeamEditorModal(
                self, self.repo, self.repo.teams[self.selected_team_id],
                self._team_applied)

    def _team_applied(self, team_id):
        self._refresh_teams(team_id)
        self._refresh_resources()
        self._pool_changed()

    def _delete_team(self):
        if not self.selected_team_id:
            return
        team = self.repo.teams[self.selected_team_id]
        if messagebox.askyesno("Delete Team",
                               f"Delete {team.name} from the resource pool?"):
            self.repo.remove_team(team.id)
            self._refresh_teams()
            self._refresh_resources()
            self._pool_changed()

    def _create_material(self):
        self.material_editor = MaterialEditorModal(
            self, self.repo, on_apply=self._material_applied)

    def _edit_material(self, material_id=None):
        if material_id:
            self._select_material(material_id)
        if self.selected_material_id:
            self.material_editor = MaterialEditorModal(
                self, self.repo,
                self.repo.materials[self.selected_material_id],
                self._material_applied)

    def _material_applied(self, material_id):
        self._refresh_materials(material_id)
        self._pool_changed()

    def _delete_material(self):
        if not self.selected_material_id:
            return
        material = self.repo.materials[self.selected_material_id]
        if messagebox.askyesno(
                "Delete Material",
                f"Delete {material.name} from the resource pool?"):
            self.repo.remove_material(material.id)
            self._refresh_materials()
            self._pool_changed()

    def _create_cost(self):
        self.cost_editor = CostEditorModal(
            self, self.repo, on_apply=self._cost_applied)

    def _edit_cost(self, cost_id=None):
        if cost_id:
            self._select_cost(cost_id)
        if self.selected_cost_id:
            self.cost_editor = CostEditorModal(
                self, self.repo,
                self.repo.costs[self.selected_cost_id],
                self._cost_applied)

    def _cost_applied(self, cost_id):
        self._refresh_costs(cost_id)
        self._pool_changed()

    def _delete_cost(self):
        if not self.selected_cost_id:
            return
        cost = self.repo.costs[self.selected_cost_id]
        if messagebox.askyesno(
                "Delete Cost Resource",
                f"Delete {cost.name} from the resource pool?"):
            self.repo.remove_cost(cost.id)
            self._refresh_costs()
            self._pool_changed()

    def _bind_shortcuts(self):
        bind_all(self, 'c', self._hotkey_copy)
        bind_all(self, 'v', self._hotkey_paste)
        bind_all(self, '.', self._hotkey_create, alt=True)
        # The direct binding above can miss Option+. on macOS because the
        # Option key changes the character (ellipsis on US layouts). Add the
        # same catch-all nets the main toolbar uses for this shortcut.
        self.bind(any_key_with(alt=True), self._alt_key_pressed, add='+')
        if IS_MACOS:
            self.bind('<KeyPress>', self._any_key_pressed, add='+')

    def _alt_key_pressed(self, event):
        if is_key(event, '.'):
            return self._hotkey_create(event)
        return None

    def _any_key_pressed(self, event):
        if is_key(event, '.') and modifiers_held(event, alt=True):
            return self._hotkey_create(event)
        return None

    def _is_focus_in_entry(self):
        try:
            focus = self.focus_get()
        except KeyError:
            return False
        return isinstance(focus, (tk.Entry, ctk.CTkEntry))

    def _hotkey_copy(self, _event=None):
        if self._is_focus_in_entry():
            return None
        self._copy_selected()
        return 'break'

    def _hotkey_paste(self, _event=None):
        if self._is_focus_in_entry():
            return None
        self._paste()
        return 'break'

    def _hotkey_create(self, _event=None):
        tab = self.tabview.get()
        if tab == "Resources":
            self._create_resource()
        elif tab == "Material":
            self._create_material()
        elif tab == "Cost":
            self._create_cost()
        else:
            self._create_team()
        return 'break'

    def _unique_resource_name(self, name):
        names = {resource.name for resource in self.repo.resources.values()}
        return self._unique_name(name, names)

    def _unique_team_name(self, name):
        names = {team.name for team in self.repo.teams.values()}
        return self._unique_name(name, names)

    def _unique_material_name(self, name):
        names = {material.name for material in self.repo.materials.values()}
        return self._unique_name(name, names)

    def _unique_cost_name(self, name):
        names = {cost.name for cost in self.repo.costs.values()}
        return self._unique_name(name, names)

    @staticmethod
    def _unique_name(name, existing):
        if name not in existing:
            return name
        base = name
        suffix = " (Copy)"
        if base.endswith(suffix):
            base = base[:-len(suffix)]
            start = 2
        else:
            start = 1
        candidate = f"{base}{suffix}" if start == 1 else name
        if candidate not in existing:
            return candidate
        index = start + 1
        while True:
            candidate = f"{base} (Copy {index})"
            if candidate not in existing:
                return candidate
            index += 1

    def _copy_selected(self):
        tab = self.tabview.get()
        if tab == "Resources":
            self._copy_resource(self.selected_resource_id)
        elif tab == "Material":
            self._copy_material(self.selected_material_id)
        elif tab == "Cost":
            self._copy_cost(self.selected_cost_id)
        else:
            self._copy_team(self.selected_team_id)

    def _copy_resource(self, resource_id):
        if not resource_id or resource_id not in self.repo.resources:
            return
        resource = self.repo.resources[resource_id]
        self.clipboard = {
            "kind": "resource",
            "data": resource.to_dict(),
        }
        logger.info("Copied resource %r (%s)", resource.name, resource_id)
        self._refresh_button_states()

    def _copy_team(self, team_id):
        if not team_id or team_id not in self.repo.teams:
            return
        team = self.repo.teams[team_id]
        self.clipboard = {
            "kind": "team",
            "data": team.to_dict(),
        }
        logger.info("Copied team %r (%s)", team.name, team_id)
        self._refresh_button_states()

    def _copy_material(self, material_id):
        if not material_id or material_id not in self.repo.materials:
            return
        material = self.repo.materials[material_id]
        self.clipboard = {
            "kind": "material",
            "data": material.to_dict(),
        }
        logger.info("Copied material %r (%s)", material.name, material_id)
        self._refresh_button_states()

    def _copy_cost(self, cost_id):
        if not cost_id or cost_id not in self.repo.costs:
            return
        cost = self.repo.costs[cost_id]
        self.clipboard = {
            "kind": "cost",
            "data": cost.to_dict(),
        }
        logger.info("Copied cost resource %r (%s)", cost.name, cost_id)
        self._refresh_button_states()

    def _paste(self):
        tab = self.tabview.get()
        if tab == "Resources":
            self._paste_resource()
        elif tab == "Material":
            self._paste_material()
        elif tab == "Cost":
            self._paste_cost()
        else:
            self._paste_team()

    def _paste_resource(self):
        if not self.clipboard or self.clipboard.get("kind") != "resource":
            return
        data = copy.deepcopy(self.clipboard["data"])
        data["id"] = self.repo.new_id("res")
        data["name"] = self._unique_resource_name(data["name"])
        data["assigned_project_ids"] = []
        resource = Resource.from_dict(data)
        self.repo.add_resource(resource)
        logger.info("Pasted resource as %r (%s)", resource.name, resource.id)
        self._refresh_resources(resource.id)
        self._pool_changed()

    def _paste_team(self):
        if not self.clipboard or self.clipboard.get("kind") != "team":
            return
        data = copy.deepcopy(self.clipboard["data"])
        data["id"] = self.repo.new_id("team")
        data["name"] = self._unique_team_name(data["name"])
        team = TeamPool(**data)
        self.repo.add_team(team)
        logger.info("Pasted team as %r (%s)", team.name, team.id)
        self._refresh_teams(team.id)
        self._pool_changed()

    def _paste_material(self):
        if not self.clipboard or self.clipboard.get("kind") != "material":
            return
        data = copy.deepcopy(self.clipboard["data"])
        data["id"] = self.repo.new_id("mat")
        data["name"] = self._unique_material_name(data["name"])
        material = MaterialResource.from_dict(data)
        self.repo.add_material(material)
        logger.info("Pasted material as %r (%s)", material.name, material.id)
        self._refresh_materials(material.id)
        self._pool_changed()

    def _paste_cost(self):
        if not self.clipboard or self.clipboard.get("kind") != "cost":
            return
        data = copy.deepcopy(self.clipboard["data"])
        data["id"] = self.repo.new_id("cost")
        data["name"] = self._unique_cost_name(data["name"])
        cost = CostResource.from_dict(data)
        self.repo.add_cost(cost)
        logger.info("Pasted cost resource as %r (%s)", cost.name, cost.id)
        self._refresh_costs(cost.id)
        self._pool_changed()

    def _refresh_button_states(self):
        if self.selected_resource_id:
            self.resource_copy_button.configure(state="normal")
        else:
            self.resource_copy_button.configure(state="disabled")
        if self.selected_team_id:
            self.team_copy_button.configure(state="normal")
        else:
            self.team_copy_button.configure(state="disabled")
        if self.selected_material_id:
            self.material_copy_button.configure(state="normal")
        else:
            self.material_copy_button.configure(state="disabled")
        if self.selected_cost_id:
            self.cost_copy_button.configure(state="normal")
        else:
            self.cost_copy_button.configure(state="disabled")
        paste_kind = self.clipboard.get("kind") if self.clipboard else None
        self.resource_paste_button.configure(
            state="normal" if paste_kind == "resource" else "disabled")
        self.team_paste_button.configure(
            state="normal" if paste_kind == "team" else "disabled")
        self.material_paste_button.configure(
            state="normal" if paste_kind == "material" else "disabled")
        self.cost_paste_button.configure(
            state="normal" if paste_kind == "cost" else "disabled")
