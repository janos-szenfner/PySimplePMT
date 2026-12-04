"""
The two dialogs that show the task form: creating a task and editing one.

WHY THIS MODULE EXISTS:
======================
Both are the same form - TaskFormDialog in taskform.py - differing in what
they seed the fields from and what they do with them afterwards. One writes
back onto a task that already exists and can delete it; the other builds a
new one, works out where in the plan it belongs, and can be left open to
enter the next.

DEVELOPMENT NOTES:
------------------
Subclasses set their seed attributes and then call _create_form() and
center_window() themselves, rather than the base calling them. A Tk widget is
only half-built until its own __init__ has run, so a base class that built
the form would be reading attributes the subclass had not set yet.
"""

import tkinter as tk
from datetime import datetime
from typing import Optional, Callable
import copy

import customtkinter as ctk

from gantt_app.core.models import Task, Project, TASK_TYPES, child_type_for
from gantt_app.utils.undoredo import (
    ProjectStateTracker, create_update_task_command,
    create_deliverable_snapshot_command, create_compound_command,
    create_restructure_tasks_command)
from gantt_app.views.taskform import TaskFormDialog
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


class EditTaskDialog(TaskFormDialog):
    """
    Dialog for editing an existing task.

    It opens at TaskFormDialog's size. Both dialogs used to narrow it, from
    when the form was one column; a 620-wide window then squeezed the tab
    strip, and it holds three tabs now.
    """

    def __init__(self, master, task: Task, project: Project,
                 on_save: Callable[[Task], None], on_delete: Callable[[str], None],
                 project_tracker: ProjectStateTracker = None,
                 on_new: Callable[[], None] = None):
        self.task = task
        self.on_delete = on_delete
        # Called by Save & New once the edit is saved; without it that
        # button just saves and closes
        self.on_new = on_new

        super().__init__(master, project, f"Edit Task: {task.name}",
                         on_save=on_save, project_tracker=project_tracker)

        self._create_form()
        self.center_window()

    # ---- what the fields start on -------------------------------------

    def form_template(self):
        """The task itself: the form opens on its current values."""
        return self.task

    def seed_name(self):
        """Its current name."""
        return self.task.name

    def seed_type_locked(self):
        """
        Never. The type is the user's to set, wherever the row sits.

        A row with a parent used to have the menu greyed out, on the
        grounds that a sub-task could not be anything else without being
        moved first. That made the type a property of the tree rather than
        of the row, and left a nested row with no way to say what it was:
        the editor refused, and indenting - the other way it could change -
        only ever went the wrong way.
        """
        return False

    # ---- the two rows only an existing task has -----------------------

    def _build_identity(self, frame):
        """
        Show the task's number, which is assigned and not editable.

        DEVELOPMENT NOTES:
        ------------------
        The number the list shows, not Task.id. The two used to be the same
        thing; they are not any more, and the identity is a key rather than
        something a reader has any use for - see Project.display_ids. Showing
        it here would put a number in front of somebody that matches nothing
        in the ID column they were just looking at.
        """
        self.id_label = ctk.CTkLabel(frame,
                                     text=self.project.display_id(self.task.id))
        self._field(frame, "ID:", self.id_label, sticky=tk.W,
                    where=self.RIGHT)

    def _build_parent(self, frame):
        """Name the parent, when there is one."""
        parent = self.seed_parent()
        name = parent.name if parent else "Unknown"
        # Sitting under another row is what makes this a sub-task; the
        # parent is named whatever the row's own type is (issue #63)
        if self.task.parent_task_id:
            self.parent_label = ctk.CTkLabel(frame, text=name)
            self._field(frame, "Parent Task:", self.parent_label,
                        sticky=tk.W)

    def _build_leading_buttons(self, frame):
        """Delete and Help, set apart on the left."""
        super()._build_leading_buttons(frame)
        ctk.CTkButton(frame, text="Delete", width=self.DELETE_WIDTH,
                      fg_color="#e74c3c", hover_color="#c0392b",
                      command=self.delete).pack(side=tk.LEFT, padx=5)

    # ---- saving --------------------------------------------------------

    def _apply(self) -> bool:
        """
        Write the form back onto the task.

        DEVELOPMENT NOTES:
        ------------------
        The whole form is read before any of it is written. A rejected date
        used to leave behind whatever had already been assigned above it, so
        a task whose save was refused for its end date had its name and type
        changed anyway - and the dialog stayed open saying nothing had been
        saved.
        """
        try:
            values = self._read_form_values()
            if values is None:
                return False

            # Capture the pre-edit task before mutating the live object. The
            # dialog has to keep self.task in step with the project, but using
            # a copy for the undo snapshot means Undo can restore the real
            # previous values.
            old_task = copy.copy(self.task)
            old_task.dependencies = [copy.copy(d) for d in self.task.dependencies]

            self._write_form_values(values)
            milestone_children, structure_before, structure_after = \
                self._normalise_saved_milestone()

            if self.project_tracker and self._record_tracked_save(
                    old_task, milestone_children, structure_before,
                    structure_after):
                return True
            self._record_untracked_save()
            return True

        except ValueError as error:
            self._report_invalid(error)
            return False

    def _read_form_values(self):
        """Read and validate every field before any of them is written."""
        # A blank name is allowed; a task need not be named. See issue #3.
        name = self.name_entry.get().strip()
        progress = self._typed_progress()
        details = self.details_text.get("1.0", tk.END).strip()
        # Read (and validate) the Advanced tab before anything is written,
        # so a bad date there stops the save with the rest untouched.
        advanced = self.advanced_tab.read_values()

        # Settle the three schedule boxes against each other (issue #31):
        # which one changed decides how the other two follow, and a changed
        # start asks for a Start No Earlier Than on its date. A container's
        # dates come from its children, so they are taken as-is.
        raw_start, raw_end, raw_duration = self._typed_schedule()
        if self.task.is_container:
            start, end, duration, snet = \
                raw_start, raw_end, raw_duration, None
        else:
            start, end, duration, snet = self.project.reconcile_schedule(
                self.task, raw_start, raw_end, raw_duration)

        # The flag is a length of nought days (issue #73): the switch writes
        # a 0 into the box, a 0 typed into the box switches the flag on, and
        # a real length typed on a milestone brings the row back to a task.
        is_milestone = (duration == 0)
        constraint_type, constraint_date = self._chosen_constraint(
            advanced, snet)

        # CPM conflict check before anything is committed: probe the task as
        # it would be, and if the constraint clashes with the network let the
        # reader Keep or Cancel it. A Cancel aborts the save.
        probe = copy.copy(self.task)
        probe.constraint_type = constraint_type
        probe.constraint_date = constraint_date
        if self._dependency_editor is not None:
            probe.dependencies = self._dependency_editor.get_links()
        if not self._constraint_permitted(probe):
            return None
        # Remove Predecessors pulls the task to meet its No-Later date; apply
        # the pulled dates over the reconciled ones here (issue #28).
        forced = self.__dict__.pop('_forced_dates', None)
        if forced is not None:
            start, end = forced

        # Task Type / Effort-Driven: reconcile the edited duration and
        # assignments against the effort maths before anything is written.
        # Leaf work items only - a container rolls its length up from its
        # children and a milestone has no effort. A cancelled conflict prompt
        # aborts the save with the live task still untouched.
        assignments = self.resource_tab.get_assignments()
        if not self.task.is_container and not is_milestone:
            reconciled = self._reconcile_effort(
                self.task, duration, assignments,
                advanced['effort_type'], advanced['effort_driven'])
            if reconciled is None:
                return None
            duration, assignments = reconciled

        return {
            'name': name,
            'progress': progress,
            'details': details,
            'advanced': advanced,
            'start': start,
            'end': end,
            'duration': duration,
            'is_milestone': is_milestone,
            'constraint_type': constraint_type,
            'constraint_date': constraint_date,
            'assignments': assignments,
        }

    def _chosen_constraint(self, advanced, snet):
        """The constraint the Save writes, advanced tab winning when edited."""
        advanced_changed = (
            advanced['constraint_type'] != self.task.constraint_type
            or advanced['constraint_date'] != self.task.constraint_date)
        if snet is not None and not advanced_changed:
            return 'SNET', snet
        return advanced['constraint_type'], advanced['constraint_date']

    def _write_form_values(self, values) -> None:
        """Write a validated form onto the live task."""
        advanced = values['advanced']
        self.task.name = values['name']
        self.task.label = self.label_entry.get().strip()
        # Whatever the menu says, wherever the row sits; see seed_type_locked
        self.task.task_type = self.task_type_var.get()
        self.task.start_date = values['start']
        self.task.end_date = values['end']
        self.task.is_milestone = values['is_milestone']
        self.task.progress = values['progress']
        # A row with children takes its length from the work inside it, so
        # nothing is written here for one. The form derives the number from
        # the two dates even where its own rules have greyed the box out, and
        # storing that froze a container at whatever its children happened to
        # span on the day it was last edited.
        if not self.task.is_container:
            self.task.duration = values['duration']
        self.task.priority = self.priority_var.get()
        self.task.status = self.status_value()
        self.task.estimated = self.estimated_flag()
        logger.debug("Task %r status updated to %s (estimated=%s)",
                     self.task.name, self.task.status, self.task.estimated)
        self.task.shape = self.shape_var.get()
        self.task.show_in_timeline = self.show_in_timeline_var.get()
        self.task.deadline = advanced['deadline']
        self.task.constraint_type = values['constraint_type']
        self.task.constraint_date = values['constraint_date']
        self.task.effort_type = advanced['effort_type']
        self.task.effort_driven = advanced['effort_driven']
        self.task.ignores_resource_calendars = \
            advanced['ignores_resource_calendars']
        logger.debug(
            "Task %r advanced set: deadline=%s constraint=%s%s",
            self.task.name,
            self.task.deadline.date() if self.task.deadline else None,
            self.task.constraint_type,
            f" on {self.task.constraint_date.date()}"
            if self.task.constraint_date else "")
        self.task.calendar_id = self.chosen_calendar_id()
        self.task.details = values['details']
        self.task.color = self.color_entry.get()
        self.task.resource_assignments = values['assignments']
        logger.info(
            "Task %s %r has %d resource assignment(s)",
            self.task.id, self.task.name,
            len(self.task.resource_assignments))
        logger.debug("Assignments for %s: %r", self.task.id,
                     self.task.resource_assignments)
        if self._dependency_editor is not None:
            # Untouched tab means untouched links
            self.task.dependencies = self._dependency_editor.get_links()

    def _normalise_saved_milestone(self):
        """Promote a milestone's children inside the same undoable save."""
        milestone_children = []
        if self.task.effective_milestone:
            milestone_children = self.project.get_subtasks(self.task.id)
        structure_before = structure_after = None
        if milestone_children:
            # A milestone cannot hold children: the rows under it move up to
            # its own level here, inside this save, where undo can see the
            # reparenting (issue #58).
            structure_before = self.project.structure_snapshot()
            self.project.normalise_milestones()
            structure_after = self.project.structure_snapshot()
        return milestone_children, structure_before, structure_after

    def _record_tracked_save(self, old_task, milestone_children,
                             structure_before, structure_after) -> bool:
        """Record the edit and its side effects as one undoable command."""
        new_task = copy.copy(self.task)
        # The task write and the Deliverables tab's membership write are one
        # Save, so they land as one undo entry: the update command and, when
        # the ticks changed, a deliverable snapshot of the membership change,
        # compounded.
        command = create_update_task_command(
            self.project, old_task.id, old_task, new_task)
        membership_command = self._deliverable_membership_command(old_task.id)
        if membership_command is not None:
            command = create_compound_command(
                [command, membership_command], name=command.name)
        if milestone_children:
            # The reparenting ran above; this leg of the save's one undo
            # entry records the before/after structure so undo puts the rows
            # back under the row they came from.
            command = create_compound_command(
                [command, create_restructure_tasks_command(
                    self.project, structure_before, structure_after,
                    "Promote the milestone's sub-tasks")],
                name=command.name)
        if not self.project_tracker.manager.execute(command):
            return False
        logger.info("Edited task %s %r with %d resource assignment(s)",
                    new_task.id, new_task.name,
                    len(new_task.resource_assignments))
        if membership_command is not None:
            logger.info(
                "Task %s now feeds deliverables %s",
                new_task.id,
                sorted(self.deliverables_tab.selected_ids()))
        logger.debug(
            "Recorded status change for task '%s': %s -> %s",
            old_task.id, old_task.status, new_task.status
        )
        if self.on_save:
            self.on_save(new_task)
        self._show_effort_warnings()
        return True

    def _record_untracked_save(self) -> None:
        """Finish a save where no undo tracker is attached."""
        chosen = self.deliverables_tab.selected_ids()
        if chosen != {d.id for d in
                      self.project.deliverables_for_task(self.task.id)}:
            self.project.set_task_deliverables(
                self.task.id, sorted(chosen))
            logger.info("Task %s now feeds deliverables %s",
                        self.task.id, sorted(chosen))

        logger.info("Edited task %s %r with %d resource assignment(s)",
                    self.task.id, self.task.name,
                    len(self.task.resource_assignments))
        if self.on_save:
            self.on_save(self.task)
        self._show_effort_warnings()

    def _deliverable_membership_command(self, task_id: str):
        """
        The undoable command the Deliverables tab's ticks become, or None.

        None when the ticks match the membership the task already has - a
        snapshot command that changes nothing would otherwise land on the
        undo history as an entry that undoes nothing, and inside a compound
        would mark the whole save as failed.
        """
        tab = getattr(self, 'deliverables_tab', None)
        if tab is None:
            return None
        chosen = tab.selected_ids()
        current = {d.id for d in self.project.deliverables_for_task(task_id)}
        if chosen == current:
            return None
        return create_deliverable_snapshot_command(
            self.project,
            lambda: self.project.set_task_deliverables(
                task_id, sorted(chosen)),
            'Assign Deliverables')

    def _start_another(self):
        """
        Close, then ask for a fresh form.

        DEVELOPMENT NOTES:
        ------------------
        Opened by whoever opened this dialog, through on_new, rather than
        built here. Adding a task means placing it in the plan and recording
        it for undo, which is the task list's job; this dialog only knows how
        to edit the one task it was given.
        """
        self.destroy()
        if self.on_new:
            self.on_new()

    def delete(self):
        """Delete the task, with undo support."""
        if self.project_tracker:
            if (self.project_tracker.remove_task(self.task.id)
                    and self.on_delete):
                self.on_delete(self.task.id)
        elif self.on_delete:
            self.on_delete(self.task.id)
        self.destroy()


class CreateTaskDialog(TaskFormDialog):
    """Dialog for creating a task, sub-task or milestone."""

    #: How long a new task runs by default, in days. One day - the
    #: reference tool's own default - not a week nobody asked for
    #: (issue #74).
    DEFAULT_LENGTH = 1
    SUBTASK_LENGTH = 1

    def __init__(self, master, project: Project,
                 task_type: str = "Task", parent_task: Task = None,
                 on_save: Callable[[Task], None] = None,
                 project_tracker: ProjectStateTracker = None):
        self.task_type = task_type
        self.parent_task = parent_task
        self.is_milestone = (task_type == "Milestone")

        titles = {
            'Milestone': "Create New Milestone",
        }
        super().__init__(master, project,
                         titles.get(task_type, "Create New Task"),
                         on_save=on_save, project_tracker=project_tracker)

        self._create_form()
        self.center_window()

    # ---- what the fields start on -------------------------------------

    def form_template(self):
        """
        A stand-in carrying the defaults for what is being created.

        DEVELOPMENT NOTES:
        ------------------
        It also serves as the Dependency tab's subject. A task being created
        has no ID yet, and that tab needs something with a parent link to
        leave invalid candidates out of the list; this is that object, so the
        defaults on the form and the ones the tab reasons about cannot drift
        apart.

        A sub-task starts with its parent and anything else starts today;
        either way the run is a day (issue #74).

        The lengths are working days and go through the project's calendar, so
        a form opened on a Friday offers a task ending the following Thursday
        rather than one two days of which fall over the weekend. A start on a
        weekend is moved to the Monday for the same reason.
        """
        calendar = self.project.plan_calendar()

        if self.parent_task and not self.is_milestone:
            start = calendar.get_next_working_day(self.parent_task.start_date)
            end = calendar.add_working_days(start, self.SUBTASK_LENGTH)
        else:
            start = calendar.get_next_working_day(datetime.now())
            end = calendar.add_working_days(start, self.DEFAULT_LENGTH)

        return Task(
            id='__new__',
            name=self.task_type,
            start_date=start,
            end_date=None if self.is_milestone else end,
            color=self.DEFAULT_COLORS.get(self.task_type,
                                          self.DEFAULT_COLORS['Task']),
            is_milestone=self.is_milestone,
            task_type=self.task_type,
            parent_task_id=self.parent_task.id if self.parent_task else None,
            # A newly created task is off the timeline until the planner puts
            # it there (issue #33): the Gantt stays empty by default and shows
            # only the tasks the PM chooses. Existing tasks, imports and
            # loaded plans keep whatever they already carry.
            show_in_timeline=False,
        )

    def seed_type_locked(self):
        """A parent chosen up front fixes the type."""
        return bool(self.parent_task)

    def seed_has_end(self):
        """A milestone has no end date at all."""
        return not self.is_milestone

    # ---- choosing a parent when none was given ------------------------

    def _build_type(self, frame):
        """The type menu, which a milestone does not offer."""
        self.task_type_var = ctk.StringVar(value=self.template.task_type)
        if self.is_milestone:
            return
        self.task_type_menu = ctk.CTkOptionMenu(
            frame, variable=self.task_type_var, values=list(TASK_TYPES),
            state=tk.DISABLED if self.seed_type_locked() else tk.NORMAL,
        )
        self._field(frame, "Type:", self.task_type_menu, where=self.LEFT)

    def _build_parent(self, frame):
        """Name the parent, when the caller picked one."""
        if self.parent_task:
            super()._build_parent(frame)

    def _resolve_parent_id(self) -> Optional[str]:
        """The ID of the parent to hang the new task off, if any."""
        return self.parent_task.id if self.parent_task else None

    # ---- saving --------------------------------------------------------

    def _apply(self) -> bool:
        """Build the task from the form and hand it to the save callback."""
        try:
            # A blank name is allowed; a task need not be named. See issue #3.
            name = self.name_entry.get().strip()

            is_milestone = self.is_milestone_var.get()
            start, end, duration = self._read_schedule()
            progress = self._typed_progress()

            # A nought typed into the box is a milestone too, switch or no
            # switch - the flag and the length say the same thing (issue #73)
            is_milestone = is_milestone or duration == 0

            parent_task_id = self._resolve_parent_id()
            task_type = self.task_type_var.get()
            if parent_task_id:
                # The level the chosen parent can hold, which is the task's
                # own type wherever the parent can hold it - a Task created
                # under a Phase stays a Task. Creating and indenting
                # settle this the same way; see models.child_type_for.
                parent = self.project.get_task_by_id(parent_task_id)
                stand_in = Task(id='__type__', name=task_type,
                                start_date=start, task_type=task_type)
                task_type = child_type_for(parent, stand_in)

            details = self.details_text.get("1.0", tk.END).strip()
            assignments = self.resource_tab.get_assignments()
            advanced = self.advanced_tab.read_values()

            task = Task(
                id=self.project.next_task_id(),
                name=name,
                label=self.label_entry.get().strip(),
                start_date=start,
                end_date=end,
                progress=progress,
                dependencies=(self._dependency_editor.get_links()
                              if self._dependency_editor else []),
                color=self.color_entry.get(),
                is_milestone=is_milestone,
                task_type=task_type,
                parent_task_id=parent_task_id,
                duration=duration,
                priority=self.priority_var.get(),
                status=self.status_value(),
                estimated=self.estimated_flag(),
                shape=self.shape_var.get(),
                show_in_timeline=self.show_in_timeline_var.get(),
                deadline=advanced['deadline'],
                constraint_type=advanced['constraint_type'],
                constraint_date=advanced['constraint_date'],
                effort_type=advanced['effort_type'],
                effort_driven=advanced['effort_driven'],
                ignores_resource_calendars=\
                    advanced['ignores_resource_calendars'],
                calendar_id=self.chosen_calendar_id(),
                details=details,
                resource_assignments=list(assignments),
            )
            task.__post_init__()
            # CPM conflict check before the task joins the plan; Cancel aborts.
            # Remove Predecessors repositions the new task in place, so the
            # stashed dates are only cleared here, not re-applied (issue #28).
            if not self._constraint_permitted(task):
                return False
            self.__dict__.pop('_forced_dates', None)
            logger.info("Created task %s %r with %d resource assignment(s)",
                        task.id, task.name, len(task.resource_assignments))
            if task.deadline or task.constraint_type != 'NA':
                logger.debug(
                    "Created task %r advanced: deadline=%s constraint=%s%s",
                    task.name,
                    task.deadline.date() if task.deadline else None,
                    task.constraint_type,
                    f" on {task.constraint_date.date()}"
                    if task.constraint_date else "")
            logger.debug("Assignments for %s: %r", task.id,
                         task.resource_assignments)
            logger.debug("Created task %r with status %s", task.name,
                         task.status)

            if self.on_save:
                self.on_save(task)

            # The Deliverables tab's ticks, applied once the task exists:
            # on_save is what adds it to the plan, so membership follows it.
            self._assign_new_task_deliverables(
                task, self.deliverables_tab.selected_ids())
            return True

        except ValueError as error:
            self._report_invalid(error)
            return False

    def _assign_new_task_deliverables(self, task, chosen) -> None:
        """Apply the deliverable ticks to the task just added to the plan."""
        if not chosen:
            return
        if self.project_tracker:
            self.project_tracker.run_deliverable_as_command(
                lambda: self.project.set_task_deliverables(
                    task.id, sorted(chosen)),
                'Assign Deliverables')
        else:
            self.project.set_task_deliverables(task.id, sorted(chosen))
        logger.info("New task %s assigned to deliverables %s",
                    task.id, sorted(chosen))

    def _start_another(self):
        """
        Clear the form for the next task, keeping the window open.

        DEVELOPMENT NOTES:
        ------------------
        Entering a run of tasks is the point of the button, and a window that
        blinks away and back loses its position and the field the user was
        about to type in.

        The dates are kept: a run of tasks almost always sits in the same part
        of the plan, so carrying them over saves setting them again. The name
        is what changes every time, and it takes the focus.
        """
        self._reset_form()

    def _reset_form(self):
        """
        Empty the form ready for the next task.

        The name goes back to being one the user has not typed in yet, so the
        emptied box is not outlined in red for the task they are about to
        name.
        """
        self.name_entry.delete(0, tk.END)
        self.label_entry.delete(0, tk.END)
        self.progress_entry.delete(0, tk.END)
        self.progress_entry.insert(0, "0")
        self.duration_entry.delete(0, tk.END)
        self.details_text.delete("1.0", tk.END)
        self._touched.discard('name')
        self._check_fields()

        if self._dependency_editor is not None:
            self._dependency_editor.links = []
            self._dependency_editor.refresh(notify=False)

        try:
            self.name_entry.focus_set()
        except tk.TclError:
            pass
