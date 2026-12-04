"""
Undo/Redo Functionality for the Gantt Project Management Tool.

This module provides a command pattern implementation for undo and redo operations.
It allows users to revert changes made to the project and reapply them.

WHY THIS MODULE EXISTS:
======================
The Gantt Project Management Tool needed a way to allow users to undo and redo
their actions. This is a common requirement for any application that allows
users to make changes to data. By implementing this as a separate module:

1. **Separation of Concerns**: The main application logic doesn't need to 
   handle the complexity of tracking changes and managing undo/redo stacks.

2. **Reusability**: The undo/redo functionality can be used with any type of
   command, not just project modifications.

3. **Testability**: The undo/redo logic can be tested independently of the
   GUI and project models.

4. **Extensibility**: New command types can be added without modifying the
   core undo/redo logic.

5. **Consistency**: Provides a consistent way to implement undoable actions
   across the entire application.

DESIGN DECISIONS:
================
1. **Command Pattern**: This module implements the Command pattern, where each
   action is encapsulated as a command object that knows how to execute and
   undo itself.

2. **Two Stacks**: Uses two stacks - one for undo (past actions) and one for
   redo (future actions that were undone).

3. **Memento Pattern**: Each command stores the state needed to undo its
   action, acting as a memento of the previous state.

4. **Project Integration**: Works with the Project model to track changes to
   tasks, project name, and other project attributes.

5. **Max History**: Limits the number of undo levels to prevent excessive
   memory usage (default: 100 levels).

RELATIONSHIP WITH OTHER MODULES:
=================================
This module is used by:
- main.py: To integrate undo/redo with the main application
- toolbar.py: To provide UI buttons for undo/redo actions

It works with:
- models.py: Uses Project and Task objects
- It doesn't depend on any specific UI framework, making it reusable

USAGE:
======
from gantt_app.utils.undoredo import UndoRedoManager, ProjectCommand

# Create manager
manager = UndoRedoManager(max_history=50)

# Execute a command (will be added to undo stack)
command = AddTaskCommand(project, task)
manager.execute(command)

# Undo the last action
manager.undo()

# Redo the last undone action
manager.redo()

# Check if undo/redo is available
can_undo = manager.can_undo()
can_redo = manager.can_redo()
"""

from dataclasses import dataclass, field
from typing import Dict, Optional, List, Callable
import copy

from gantt_app.core.models import Project, Task
from gantt_app.core.resource_model import ResourceRepository
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


LABEL_RESTRUCTURE_TASKS = "Restructure Tasks"
LABEL_CHANGE_TASKS = "Change Tasks"
LABEL_CHANGE_DELIVERABLES = "Change Deliverables"
LABEL_CHANGE_RESOURCE_POOL = "Change Resource Pool"


@dataclass
class Command:
    """
    Base class for all undoable commands.
    
    The Command pattern encapsulates an action and its reverse (undo) action.
    Each command knows how to:
    - execute(): Perform the action
    - undo(): Reverse the action
    
    CONCRETE COMMANDS:
    ------------------
    Subclasses must implement:
    - execute(): Perform the action
    - undo(): Reverse the action
    
    DEVELOPMENT NOTES:
    ------------------
    This is an abstract base class. All concrete commands should inherit from
    this and implement the execute() and undo() methods.
    
    The command should store all the information it needs to both execute and
    undo its action. This typically includes:
    - The target object (e.g., Project, Task)
    - The old state (for undo)
    - The new state or action parameters (for execute)
    """
    # Name of the command for display purposes
    name: str = field(default="Command", init=False)
    
    def execute(self) -> bool:
        """
        Execute the command.
        
        RETURNS:
        --------
        bool
            True if execution was successful, False otherwise
        """
        raise NotImplementedError("Subclasses must implement execute()")
    
    def undo(self) -> bool:
        """
        Undo the command (reverse the action).
        
        RETURNS:
        --------
        bool
            True if undo was successful, False otherwise
        """
        raise NotImplementedError("Subclasses must implement undo()")


@dataclass
class AddTaskCommand(Command):
    """
    Command to add a task to a project.
    
    This command adds a task to the project's task list. When undone, it
    removes the task from the project.
    
    PARAMETERS:
    -----------
    project : Project
        The project to add the task to
    task : Task
        The task to add
    
    DEVELOPMENT NOTES:
    ------------------
    When the command is executed, it adds the task to the project.
    When undone, it removes the task by its ID.
    
    The task object is stored so it can be re-added if the command is redone.
    """
    project: Project
    task: Task
    name: str = field(default="", init=False)
    
    def __post_init__(self):
        self.name = f"Add Task: {self.task.name}"
    
    def execute(self) -> bool:
        """Add the task to the project."""
        # Store the current state in case we need to restore it
        # (e.g., if the task ID already exists)
        if self.task.id in [t.id for t in self.project.tasks]:
            return False
        
        self.project.add_task(self.task)
        return True
    
    def undo(self) -> bool:
        """Remove the task from the project."""
        return self.project.remove_task(self.task.id)


@dataclass
class RemoveTaskCommand(Command):
    """
    Command to remove a task from a project.
    
    This command removes a task from the project. When undone, it re-adds
    the task at its original position.
    
    PARAMETERS:
    -----------
    project : Project
        The project to remove the task from
    task_id : str
        The ID of the task to remove
    task : Task
        The actual task object (stored for redo)
    index : int
        The original index of the task in the project (for redo)
    
    DEVELOPMENT NOTES:
    ------------------
    Undo restores the whole task list rather than re-inserting the one task
    at its index, because removing a task does more than drop it: Project's
    remove_task also deletes every sub-task beneath it, and strips the
    removed ID out of the dependencies of everything left. Putting back only
    the named task lost the sub-tasks for good and left the surviving links
    broken, so deleting a parent and undoing it destroyed its children.

    The dependencies are snapshotted separately because they are rewritten in
    place on tasks that survive the removal - those Task objects are the same
    ones the restored list holds, so the list alone does not carry them.

    The deliverables are snapshotted for the same reason: removing a task
    prunes its id out of every deliverable's task_ids and re-rolls their
    progress, and the undo has to put both back.

    The snapshot is taken in execute rather than at construction so redo goes
    through exactly the same path as the original removal.
    """
    project: Project
    task_id: str
    task: Task
    index: int
    name: str = field(default="", init=False)
    _previous_tasks: Optional[List[Task]] = field(default=None, init=False,
                                                  repr=False)
    _previous_dependencies: Optional[Dict[str, list]] = field(
        default=None, init=False, repr=False)
    _previous_deliverables: Optional[Dict[str, dict]] = field(
        default=None, init=False, repr=False)

    def __post_init__(self):
        self.name = f"Remove Task: {self.task.name}"

    def execute(self) -> bool:
        """Remove the task, remembering enough to put everything back."""
        self._previous_tasks = list(self.project.tasks)
        self._previous_dependencies = {
            task.id: [copy.copy(link) for link in task.dependencies]
            for task in self.project.tasks
        }
        self._previous_deliverables = {
            deliverable.id: {
                name: copy.copy(getattr(deliverable, name))
                for name in DeliverableSnapshotCommand.FIELDS
            }
            for deliverable in self.project.deliverables
        }
        return self.project.remove_task(self.task_id)

    def undo(self) -> bool:
        """Restore the task list as it was before the removal."""
        if self._previous_tasks is None:
            # Never executed; restore what little is known
            self.project.tasks.insert(self.index, self.task)
            self.project._id_to_task = None
        else:
            self.project.tasks = list(self._previous_tasks)
            self._restore_task_dependencies()
            self._restore_deliverable_snapshots()

        self.project._update_dates()
        return True

    def _restore_task_dependencies(self) -> None:
        """Put each restored task's remembered dependency list back."""
        for task in self.project.tasks:
            links = self._previous_dependencies.get(task.id)
            if links is not None:
                task.dependencies = [copy.copy(link) for link in links]

    def _restore_deliverable_snapshots(self) -> None:
        """Put the deliverable fields touched by the removal back."""
        if self._previous_deliverables is None:
            return
        for deliverable in self.project.deliverables:
            fields = self._previous_deliverables.get(deliverable.id)
            if fields is None:
                continue
            for name, value in fields.items():
                setattr(deliverable, name, copy.copy(value))


@dataclass
class UpdateTaskCommand(Command):
    """
    Command to update a task's properties.
    
    This command updates one or more properties of a task. When undone, it
    restores the original property values.
    
    PARAMETERS:
    -----------
    project : Project
        The project containing the task
    task_id : str
        The ID of the task to update
    old_task : Task
        The task with its original properties (for undo)
    new_task : Task
        The task with its new properties (for execute)
    
    DEVELOPMENT NOTES:
    ------------------
    This command stores both the old and new versions of the task.
    When executed, it replaces the old task with the new one.
    When undone, it replaces the new task with the old one.
    
    Note: The task IDs must match for this to work correctly.
    """
    project: Project
    task_id: str
    old_task: Task
    new_task: Task
    name: str = field(default="", init=False)
    
    def __post_init__(self):
        self.name = f"Update Task: {self.old_task.name}"
    
    def _dates_changed(self) -> bool:
        """Whether the date properties differ between the two snapshots."""
        return (
            self.old_task.start_date != self.new_task.start_date
            or self.old_task.end_date != self.new_task.end_date
            or self.old_task.duration != self.new_task.duration
        )

    def execute(self) -> bool:
        """Update the task with new properties."""
        # Find and replace the task
        for i, task in enumerate(self.project.tasks):
            if task.id == self.task_id:
                self.project.tasks[i] = self.new_task
                self.project._id_to_task = None
                if (self.new_task.parent_task_id
                        != self.old_task.parent_task_id):
                    # A parent change moves the row in the grid; the flat
                    # list is the order that is saved, exported and
                    # numbered, so it is put back in step (issue #64).
                    self.project.tasks = self.project.display_order()
                if self._dates_changed():
                    self.project.reschedule(forward_only=False)
                else:
                    self.project._update_dates()
                return True
        return False

    def undo(self) -> bool:
        """Restore the task to its original properties."""
        for i, task in enumerate(self.project.tasks):
            if task.id == self.task_id:
                self.project.tasks[i] = self.old_task
                self.project._id_to_task = None
                if (self.new_task.parent_task_id
                        != self.old_task.parent_task_id):
                    self.project.tasks = self.project.display_order()
                if self._dates_changed():
                    self.project.reschedule(forward_only=False)
                else:
                    self.project._update_dates()
                return True
        return False


@dataclass
class UpdateProjectNameCommand(Command):
    """
    Command to update the project name.
    
    This command changes the project's name. When undone, it restores
    the original name.
    
    PARAMETERS:
    -----------
    project : Project
        The project to update
    old_name : str
        The original project name (for undo)
    new_name : str
        The new project name (for execute)
    
    DEVELOPMENT NOTES:
    ------------------
    This is a simple command that just swaps the project name back and forth.
    The undo operation is straightforward since we're just changing a string.
    """
    project: Project
    old_name: str
    new_name: str
    name: str = field(default="", init=False)
    
    def __post_init__(self):
        self.name = f"Update Project Name: {self.new_name}"
    
    def execute(self) -> bool:
        """Set the project name to the new name."""
        self.project.name = self.new_name
        self.project.name_was_set = True
        return True

    def undo(self) -> bool:
        """Restore the project name to the old name."""
        # The flag is not rewound: a rename that was undone still
        # happened, and undoing it does not make the plan unnamed again.
        self.project.name = self.old_name
        return True


@dataclass
class RestructureTasksCommand(Command):
    """
    Command to change where tasks sit in the hierarchy.

    PARAMETERS:
    -----------
    project : Project
        The project whose structure changed.
    old_snapshot : tuple
        Project.structure_snapshot() taken before the change.
    new_snapshot : tuple
        The same, taken after it.
    label : str
        What to call the change in the undo history.

    DEVELOPMENT NOTES:
    ------------------
    Indenting rewrites parent_task_id and task_type on the Task objects
    themselves, so ReorderTasksCommand cannot undo it: both of its orderings
    hold the same objects, and restoring one puts the list back while leaving
    every task's parent where the indent left it.
    """
    project: Project
    old_snapshot: tuple
    new_snapshot: tuple
    label: str = LABEL_RESTRUCTURE_TASKS
    name: str = field(default="", init=False)

    def __post_init__(self):
        self.name = self.label

    def execute(self) -> bool:
        """Apply the new structure."""
        self.project.restore_structure(self.new_snapshot)
        return True

    def undo(self) -> bool:
        """Restore the previous structure."""
        self.project.restore_structure(self.old_snapshot)
        return True


@dataclass
class ReorderTasksCommand(Command):
    """
    Command to change the order of the tasks in a project.

    PARAMETERS:
    -----------
    project : Project
        The project whose task order changed.
    old_order : List[Task]
        The task list as it was before the move (for undo).
    new_order : List[Task]
        The task list after the move (for execute).

    DEVELOPMENT NOTES:
    ------------------
    Moving a row is the one edit that changes no task at all - only the
    order of the list holding them - so UpdateTaskCommand, which swaps one
    task for another, cannot express it. Both orders hold the same Task
    objects, so this stores two orderings rather than copies.
    """
    project: Project
    old_order: List[Task]
    new_order: List[Task]
    name: str = field(default="", init=False)

    def __post_init__(self):
        self.name = "Reorder Tasks"

    def execute(self) -> bool:
        """Apply the new order."""
        self.project.tasks = list(self.new_order)
        return True

    def undo(self) -> bool:
        """Restore the previous order."""
        self.project.tasks = list(self.old_order)
        return True


@dataclass
class SnapshotCommand(Command):
    """
    Command that records whatever one action did to the task list.

    PARAMETERS:
    -----------
    project : Project
        The project the action changes.
    apply : Callable[[], bool]
        The action itself. Run once, by execute; it returns False when it
        turned out to change nothing, and the command is then discarded
        rather than left on the history as an entry that undoes nothing.
    label : str
        What to call the change in the undo history.

    DEVELOPMENT NOTES:
    ------------------
    The other commands each know the shape of their own edit - one task
    added, one moved, one property changed. A paste has no such shape: it
    adds rows, re-parents them, positions them among their new siblings,
    rewrites their links and renumbers every ID in the plan. Spelling that
    out as a CompoundCommand of smaller commands means keeping the two
    descriptions of one operation in step forever.

    So this records the state instead of the steps: what every row was
    before, and what every row is after. Undo puts the first back, redo puts
    the second back, and neither needs to know what the action did.

    Both snapshots hold the live Task objects rather than copies, so a row
    that survives the action is the same object throughout and keeps
    whatever else points at it. What is copied is everything such an action
    sets on the objects themselves - see FIELDS - because restoring an
    ordering alone would leave all of it as the action left it. That is the
    same reason RestructureTasksCommand captures parents rather than order
    alone.

    The dates are in there because linking reschedules. Without them, undoing
    a link took the link out and left the row sitting where the link had
    pushed it - a plan half reverted, which is worse than either end of it.

    The deliverables are in there too: a task action can reach them - a
    delete prunes the removed id out of every deliverable's task_ids and
    re-rolls their progress - so the other collection is restored with the
    same before/after pair rather than left as the action had it. The
    resource pool and each task's assignments are in there for the same
    reason: the usage grid's delete removes an entity and prunes it out of
    every task's resource_assignments in one gesture.
    """

    #: What an action recorded this way can change about a row, and so what
    #: has to be put back. Anything the scheduling passes write belongs here:
    #: they run as part of the action, and undoing the action has to undo
    #: what they did to every row the change reached, not only to the row the
    #: user touched.
    FIELDS = ('id', 'parent_task_id', 'task_type',
              'start_date', 'end_date', 'duration',
              # show_in_timeline is here so the right-click Add to Timeline
              # (issue #34), which flips it as a snapshot action, undoes.
              'show_in_timeline')
    project: Project
    apply: Callable[[], bool]
    label: str = LABEL_CHANGE_TASKS
    name: str = field(default="", init=False)
    _before: Optional[list] = field(default=None, init=False, repr=False)
    _after: Optional[list] = field(default=None, init=False, repr=False)

    def __post_init__(self):
        self.name = self.label

    def execute(self) -> bool:
        """Run the action the first time; put its result back on a redo."""
        if self._after is not None:
            self._restore(self._after)
            return True

        before = self._snapshot()
        if not self.apply():
            return False

        self._before = before
        self._after = self._snapshot()
        return True

    def undo(self) -> bool:
        """Put the task list back as it was before the action."""
        if self._before is None:
            return False
        self._restore(self._before)
        return True

    def _snapshot(self) -> tuple:
        """Every row, and the parts of it this kind of action rewrites."""
        tasks = [
            (task,
             {name: getattr(task, name) for name in self.FIELDS},
             [copy.copy(link) for link in task.dependencies],
             # Copied entry by entry, not aliased: an action can edit the
             # list in place, and a snapshot holding the live list would
             # be edited with it.
             [dict(a) for a in task.resource_assignments])
            for task in self.project.tasks
        ]
        deliverables = [
            (deliverable,
             {name: copy.copy(getattr(deliverable, name))
              for name in DeliverableSnapshotCommand.FIELDS})
            for deliverable in self.project.deliverables
        ]
        # to_dict already answers a fresh plain-data tree - mutating it
        # cannot reach the live repository, so a deepcopy on top of it
        # would copy a snapshot that shares nothing to begin with.
        pool = self.project.resource_repository.to_dict()
        return tasks, deliverables, pool

    def _restore(self, snapshot: tuple) -> None:
        """Put back a snapshot taken by _snapshot."""
        tasks, deliverables, pool = snapshot
        self.project.tasks = [row[0] for row in tasks]
        for task, fields, links, assignments in tasks:
            for name, value in fields.items():
                setattr(task, name, value)
            task.dependencies = [copy.copy(link) for link in links]
            task.resource_assignments = [dict(a) for a in assignments]
        self.project.deliverables = [row[0] for row in deliverables]
        for deliverable, fields in deliverables:
            for name, value in fields.items():
                setattr(deliverable, name, copy.copy(value))
        _restore_pool(self.project, pool)
        self.project._update_dates()


@dataclass
class DeliverableSnapshotCommand(Command):
    """
    Command that records whatever one action did to the deliverables list.

    PARAMETERS:
    -----------
    project : Project
        The project the action changes.
    apply : Callable[[], bool]
        The action. Returns False when it changed nothing.
    label : str
        What to call the change in the undo history.

    DEVELOPMENT NOTES:
    ------------------
    The SnapshotCommand idea pointed at the other collection. A deliverable
    edit - a paste, a re-parent, a bulk status change - has no simpler
    honest description than the list before and the list after, so the same
    record-the-state approach applies.

    Every field a deliverable carries is captured, not a picked set:
    deliverables take no part in scheduling, so nothing outside the action
    rewrites one - but capture is cheap and a field left out is a field
    undo cannot put back.
    """

    #: What an action recorded this way can change about a deliverable, and
    #: so what has to be put back. The whole row, less the identity.
    FIELDS = ('name', 'parent_id', 'status', 'progress', 'weight',
              'assignees', 'due_date', 'priority', 'tags', 'details',
              'task_ids')

    project: Project
    apply: Callable[[], bool]
    label: str = LABEL_CHANGE_DELIVERABLES
    name: str = field(default="", init=False)
    _before: Optional[list] = field(default=None, init=False, repr=False)
    _after: Optional[list] = field(default=None, init=False, repr=False)

    def __post_init__(self):
        self.name = self.label

    def execute(self) -> bool:
        """Run the action the first time; put its result back on a redo."""
        if self._after is not None:
            self._restore(self._after)
            return True

        before = self._snapshot()
        if not self.apply():
            return False

        self._before = before
        self._after = self._snapshot()
        return True

    def undo(self) -> bool:
        """Put the deliverables back as they were before the action."""
        if self._before is None:
            return False
        self._restore(self._before)
        return True

    def _snapshot(self) -> list:
        """Every deliverable, and the parts of it an action rewrites."""
        return [
            (deliverable,
             {name: copy.copy(getattr(deliverable, name))
              for name in self.FIELDS})
            for deliverable in self.project.deliverables
        ]

    def _restore(self, snapshot: list) -> None:
        """Put back a snapshot taken by _snapshot."""
        self.project.deliverables = [row[0] for row in snapshot]
        for deliverable, fields in snapshot:
            for name, value in fields.items():
                setattr(deliverable, name, copy.copy(value))


def _restore_pool(project: Project, data: dict) -> None:
    """
    Put a serialized resource pool back, keeping the repository's identity.

    The swap is in place rather than a new ResourceRepository on the
    project: the settings window and the boards hold the repository the
    project was built with, and re-pointing it would leave them reading
    the pool undo replaced.
    """
    loaded = ResourceRepository.from_dict(copy.deepcopy(data or {}))
    repo = project.resource_repository
    repo.resources = loaded.resources
    repo.teams = loaded.teams
    repo.materials = loaded.materials
    repo.costs = loaded.costs


@dataclass
class ResourcePoolSnapshotCommand(Command):
    """
    Command that records whatever one action did to the resource pool.

    PARAMETERS:
    -----------
    project : Project
        The project whose resource_repository the action changes.
    apply : Callable[[], bool]
        The action. Returns False when it changed nothing.
    label : str
        What to call the change in the undo history.

    DEVELOPMENT NOTES:
    ------------------
    The SnapshotCommand reading pointed at the pool. The pool is already
    serialized whole - to_dict/from_dict is the repository's own round
    trip - so the honest before/after is the serialized form rather than
    a picked set of fields on each entity.

    A command can also be pre-seeded with _before/_after - the modal
    editors write through the repository themselves, so the grid records
    what they did instead of running the change a second time. See
    ProjectStateTracker.record_resource_pool_change.
    """

    project: Project
    apply: Callable[[], bool]
    label: str = LABEL_CHANGE_RESOURCE_POOL
    name: str = field(default="", init=False)
    _before: Optional[dict] = field(default=None, init=False, repr=False)
    _after: Optional[dict] = field(default=None, init=False, repr=False)

    def __post_init__(self):
        self.name = self.label

    def execute(self) -> bool:
        """Run the action the first time; put its result back on a redo."""
        if self._after is not None:
            _restore_pool(self.project, self._after)
            return True

        before = self._snapshot()
        if not self.apply():
            return False

        self._before = before
        self._after = self._snapshot()
        return True

    def undo(self) -> bool:
        """Put the pool back as it was before the action."""
        if self._before is None:
            return False
        _restore_pool(self.project, self._before)
        return True

    def _snapshot(self) -> dict:
        """The whole pool, serialized - fresh data nothing else mutates."""
        return copy.deepcopy(
            self.project.resource_repository.to_dict())


@dataclass
class CompoundCommand(Command):
    """
    A command that combines multiple commands into one.
    
    This is useful for operations that consist of multiple steps but should
    be treated as a single undoable action.
    
    PARAMETERS:
    -----------
    commands : List[Command]
        The list of commands to execute together
    name : str
        A name for this compound command
    
    DEVELOPMENT NOTES:
    ------------------
    When executed, all commands are executed in order.
    When undone, all commands are undone in reverse order.
    
    This ensures that complex operations can be undone as a single action.
    
    Example: If you add a task and then set a dependency, these two actions
    should be undoable together as a single "Add task with dependency" operation.
    """
    commands: List[Command] = field(default_factory=list)
    name: str = "Compound Command"
    
    def execute(self) -> bool:
        """Execute all commands in order."""
        success = True
        for command in self.commands:
            if not command.execute():
                success = False
        return success
    
    def undo(self) -> bool:
        """Undo all commands in reverse order."""
        success = True
        for command in reversed(self.commands):
            if not command.undo():
                success = False
        return success


class UndoRedoManager:
    """
    Manages undo and redo operations for a project.
    
    This class maintains two stacks:
    - undo_stack: Commands that have been executed and can be undone
    - redo_stack: Commands that have been undone and can be redone
    
    It provides methods to:
    - execute(): Run a command and add it to the undo stack
    - undo(): Undo the last command and add it to the redo stack
    - redo(): Redo the last undone command and add it back to the undo stack
    - clear(): Clear all undo/redo history
    
    PARAMETERS:
    -----------
    max_history : int, optional
        Maximum number of commands to keep in history (default: 100)
        When this limit is reached, oldest commands are removed.
    
    DEVELOPMENT NOTES:
    ------------------
    This class follows the Memento pattern by storing the state of commands
    that can be used to restore previous states.
    
    The undo/redo stacks work as follows:
    1. When a command is executed via execute(), it's added to undo_stack
    2. When undo() is called, the last command from undo_stack is popped,
       its undo() method is called, and it's pushed to redo_stack
    3. When redo() is called, the last command from redo_stack is popped,
       its execute() method is called, and it's pushed back to undo_stack
    
    Memory management: When the undo stack exceeds max_history, the oldest
    commands are removed. This prevents excessive memory usage for long
    sessions with many changes.
    """
    
    def __init__(self, max_history: int = 100):
        self.max_history = max_history
        self.undo_stack: List[Command] = []
        self.redo_stack: List[Command] = []
        self._current_project: Optional[Project] = None
    
    def set_project(self, project: Project):
        """
        Set the current project for this manager.
        
        PARAMETERS:
        -----------
        project : Project
            The project to manage undo/redo for
        """
        self._current_project = project
    
    def execute(self, command: Command) -> bool:
        """
        Execute a command and add it to the undo stack.
        
        PARAMETERS:
        -----------
        command : Command
            The command to execute
            
        RETURNS:
        --------
        bool
            True if execution was successful, False otherwise
            
        DEVELOPMENT NOTES:
        ------------------
        This method:
        1. Executes the command
        2. If successful, adds it to the undo stack
        3. Clears the redo stack (since new actions invalidate the redo history)
        4. Enforces the max_history limit
        """
        # Execute the command
        logger.info("Executing command: %s", getattr(command, 'name', type(command).__name__))
        if not command.execute():
            logger.warning("Command execution failed: %s", getattr(command, 'name', type(command).__name__))
            return False
        
        # Add to undo stack
        self.undo_stack.append(command)
        logger.info("Command executed and added to undo stack: %s", getattr(command, 'name', type(command).__name__))
        
        # Clear redo stack (new actions invalidate redo history)
        self.redo_stack.clear()
        
        # Enforce max history limit
        if len(self.undo_stack) > self.max_history:
            self.undo_stack = self.undo_stack[-self.max_history:]
        
        return True
    
    def undo(self) -> bool:
        """
        Undo the last executed command.
        
        RETURNS:
        --------
        bool
            True if undo was successful, False if there was nothing to undo
            
        DEVELOPMENT NOTES:
        ------------------
        This method:
        1. Pops the last command from the undo stack
        2. Calls its undo() method
        3. Pushes the command to the redo stack
        4. Returns False if the undo stack was empty
        """
        if not self.can_undo():
            logger.debug("Undo requested but undo stack is empty")
            return False
        
        # Get the last command
        command = self.undo_stack.pop()
        logger.info("Undoing command: %s", getattr(command, 'name', type(command).__name__))
        
        # Undo it
        if not command.undo():
            # If undo failed, put it back
            logger.warning("Undo failed for command: %s", getattr(command, 'name', type(command).__name__))
            self.undo_stack.append(command)
            return False
        
        # Add to redo stack
        self.redo_stack.append(command)
        logger.info("Undo successful: %s", getattr(command, 'name', type(command).__name__))
        
        return True
    
    def redo(self) -> bool:
        """
        Redo the last undone command.
        
        RETURNS:
        --------
        bool
            True if redo was successful, False if there was nothing to redo
            
        DEVELOPMENT NOTES:
        ------------------
        This method:
        1. Pops the last command from the redo stack
        2. Calls its execute() method
        3. Pushes the command back to the undo stack
        4. Returns False if the redo stack was empty
        """
        if not self.can_redo():
            logger.debug("Redo requested but redo stack is empty")
            return False
        
        # Get the last undone command
        command = self.redo_stack.pop()
        logger.info("Redoing command: %s", getattr(command, 'name', type(command).__name__))
        
        # Execute it
        if not command.execute():
            # If execute failed, put it back
            logger.warning("Redo failed for command: %s", getattr(command, 'name', type(command).__name__))
            self.redo_stack.append(command)
            return False
        
        # Add back to undo stack
        self.undo_stack.append(command)
        logger.info("Redo successful: %s", getattr(command, 'name', type(command).__name__))
        
        return True
    
    def can_undo(self) -> bool:
        """
        Check if there are commands that can be undone.
        
        RETURNS:
        --------
        bool
            True if undo is possible, False otherwise
        """
        return len(self.undo_stack) > 0
    
    def can_redo(self) -> bool:
        """
        Check if there are commands that can be redone.
        
        RETURNS:
        --------
        bool
            True if redo is possible, False otherwise
        """
        return len(self.redo_stack) > 0
    
    def clear(self):
        """
        Clear all undo and redo history.
        
        DEVELOPMENT NOTES:
        ------------------
        This is typically called when:
        - A new project is loaded
        - The user starts a new project
        - The application is reset
        """
        self.undo_stack.clear()
        self.redo_stack.clear()
    
    def get_undo_description(self) -> str:
        """
        Get a description of the next undo action.
        
        RETURNS:
        --------
        str
            Description of the next undo action, or empty string if none
        """
        if self.can_undo():
            return f"Undo: {self.undo_stack[-1].name}"
        return ""
    
    def get_redo_description(self) -> str:
        """
        Get a description of the next redo action.
        
        RETURNS:
        --------
        str
            Description of the next redo action, or empty string if none
        """
        if self.can_redo():
            return f"Redo: {self.redo_stack[-1].name}"
        return ""


# Factory functions for creating commands
def create_add_task_command(project: Project, task: Task) -> AddTaskCommand:
    """
    Create a command to add a task to a project.
    
    PARAMETERS:
    -----------
    project : Project
        The project to add the task to
    task : Task
        The task to add
        
    RETURNS:
    --------
    AddTaskCommand
        A command that adds the task when executed
    """
    return AddTaskCommand(project=project, task=task)


def create_remove_task_command(project: Project, task_id: str, task: Task, index: int) -> RemoveTaskCommand:
    """
    Create a command to remove a task from a project.
    
    PARAMETERS:
    -----------
    project : Project
        The project to remove the task from
    task_id : str
        The ID of the task to remove
    task : Task
        The task object (for redo)
    index : int
        The index of the task in the project (for redo)
        
    RETURNS:
    --------
    RemoveTaskCommand
        A command that removes the task when executed
    """
    return RemoveTaskCommand(project=project, task_id=task_id, task=task, index=index)


def create_update_task_command(project: Project, task_id: str, old_task: Task, new_task: Task) -> UpdateTaskCommand:
    """
    Create a command to update a task's properties.
    
    PARAMETERS:
    -----------
    project : Project
        The project containing the task
    task_id : str
        The ID of the task to update
    old_task : Task
        The task with its original properties
    new_task : Task
        The task with its new properties
        
    RETURNS:
    --------
    UpdateTaskCommand
        A command that updates the task when executed
    """
    return UpdateTaskCommand(project=project, task_id=task_id, old_task=old_task, new_task=new_task)


def create_restructure_tasks_command(project: Project, old_snapshot,
                                     new_snapshot,
                                     label: str = LABEL_RESTRUCTURE_TASKS
                                     ) -> RestructureTasksCommand:
    """
    Create a command to change where tasks sit in the hierarchy.

    PARAMETERS:
    -----------
    project : Project
        The project whose structure changed
    old_snapshot, new_snapshot : tuple
        Project.structure_snapshot() from before and after the change
    label : str
        What to call it in the undo history

    RETURNS:
    --------
    RestructureTasksCommand
        A command that applies the new structure when executed
    """
    return RestructureTasksCommand(project=project, old_snapshot=old_snapshot,
                                   new_snapshot=new_snapshot, label=label)


def create_reorder_tasks_command(project: Project, old_order: List[Task],
                                 new_order: List[Task]) -> ReorderTasksCommand:
    """
    Create a command to change the order of a project's tasks.

    PARAMETERS:
    -----------
    project : Project
        The project whose task order changed
    old_order : List[Task]
        The task list before the move
    new_order : List[Task]
        The task list after the move

    RETURNS:
    --------
    ReorderTasksCommand
        A command that applies the new order when executed
    """
    return ReorderTasksCommand(project=project, old_order=old_order,
                               new_order=new_order)


def create_update_project_name_command(project: Project, old_name: str, new_name: str) -> UpdateProjectNameCommand:
    """
    Create a command to update the project name.
    
    PARAMETERS:
    -----------
    project : Project
        The project to update
    old_name : str
        The original project name
    new_name : str
        The new project name
        
    RETURNS:
    --------
    UpdateProjectNameCommand
        A command that updates the project name when executed
    """
    return UpdateProjectNameCommand(project=project, old_name=old_name, new_name=new_name)


def create_snapshot_command(project: Project, apply: Callable[[], bool],
                            label: str = LABEL_CHANGE_TASKS
                            ) -> SnapshotCommand:
    """
    Create a command that records whatever an action did to the task list.

    PARAMETERS:
    -----------
    project : Project
        The project the action changes.
    apply : Callable[[], bool]
        The action. Returns False when it changed nothing.
    label : str
        What to call it in the undo history.

    RETURNS:
    --------
    SnapshotCommand
        The command, not yet executed.
    """
    return SnapshotCommand(project, apply, label)


def create_deliverable_snapshot_command(
        project: Project, apply: Callable[[], bool],
        label: str = LABEL_CHANGE_DELIVERABLES) -> DeliverableSnapshotCommand:
    """
    Create a command that records whatever an action did to deliverables.

    The deliverable reading of create_snapshot_command - see it for the
    shape.
    """
    return DeliverableSnapshotCommand(project, apply, label)


def create_resource_pool_snapshot_command(
        project: Project, apply: Callable[[], bool],
        label: str = LABEL_CHANGE_RESOURCE_POOL
        ) -> ResourcePoolSnapshotCommand:
    """
    Create a command that records whatever an action did to the pool.

    The pool reading of create_snapshot_command - see it for the shape.
    """
    return ResourcePoolSnapshotCommand(project, apply, label)


def create_compound_command(commands: List[Command], name: str = "Compound Command") -> CompoundCommand:
    """
    Create a compound command from multiple commands.
    
    PARAMETERS:
    -----------
    commands : List[Command]
        The list of commands to combine
    name : str, optional
        A name for the compound command
        
    RETURNS:
    --------
    CompoundCommand
        A command that executes all sub-commands together
    """
    return CompoundCommand(commands=commands, name=name)


# Helper class for managing project state changes
class ProjectStateTracker:
    """
    Helper class that makes it easier to create undoable commands for project changes.
    
    This class wraps a project and an undo/redo manager, providing convenience
    methods for common operations that automatically create the appropriate commands.
    
    PARAMETERS:
    -----------
    project : Project
        The project to track
    manager : UndoRedoManager
        The undo/redo manager to use
    
    DEVELOPMENT NOTES:
    ------------------
    This class provides a more convenient API for creating undoable actions.
    Instead of manually creating commands, you can use methods like:
    
    - add_task(task): Adds a task and creates an undoable command
    - remove_task(task_id): Removes a task and creates an undoable command
    - update_task(task_id, **kwargs): Updates a task and creates an undoable command
    
    This makes it easier to integrate undo/redo with the application logic.
    """
    
    def __init__(self, project: Project, manager: UndoRedoManager):
        self.project = project
        self.manager = manager
        self.manager.set_project(project)
    
    def add_task(self, task: Task) -> bool:
        """
        Add a task to the project with undo support.
        
        PARAMETERS:
        -----------
        task : Task
            The task to add
            
        RETURNS:
        --------
        bool
            True if successful, False otherwise
        """
        command = create_add_task_command(self.project, task)
        return self.manager.execute(command)
    
    def remove_task(self, task_id: str) -> bool:
        """
        Remove a task from the project with undo support.
        
        PARAMETERS:
        -----------
        task_id : str
            The ID of the task to remove
            
        RETURNS:
        --------
        bool
            True if successful, False otherwise
        """
        # Find the task and its index
        task = self.project.get_task_by_id(task_id)
        if not task:
            logger.warning("Cannot remove task %s: no such task", task_id)
            return False
        
        try:
            index = self.project.tasks.index(task)
        except ValueError:
            logger.warning("Cannot remove task %s: it is not in the task "
                           "list", task_id)
            return False
        
        command = create_remove_task_command(self.project, task_id, task, index)
        return self.manager.execute(command)
    
    def update_task(self, task_id: str, old_task: Optional[Task] = None,
                    **kwargs) -> bool:
        """
        Update a task's properties with undo support.
        
        PARAMETERS:
        -----------
        task_id : str
            The ID of the task to update
        old_task : Optional[Task]
            A pre-built snapshot of the task before the change. When a caller
            already holds this snapshot (for example a dialog that needs to
            keep the live task in sync), passing it avoids capturing the
            already-mutated live task and makes undo restore the real previous
            state.
        **kwargs
            The properties to update (name, start_date, end_date, progress, etc.)
            
        RETURNS:
        --------
        bool
            True if successful, False otherwise
        """
        # Find the task
        task = self.project.get_task_by_id(task_id)
        if not task:
            return False
        
        # Store the old task.
        #
        # copy.copy bypasses __setattr__ and leaves the copy sharing the very
        # DependencyList the live task holds, so a caller that later mutates
        # that list in place would rewrite this undo snapshot too. The links
        # are copied individually because Task.add_dependency updates an
        # existing Dependency in place rather than replacing it.
        if old_task is None:
            old_task = copy.copy(task)
            old_task.dependencies = [copy.copy(d) for d in task.dependencies]
        
        # Create a new task with the updated properties
        # We'll use the same ID and just update the specified properties
        new_task_data = {
            'id': task.id,
            'name': kwargs.get('name', task.name),
            'start_date': kwargs.get('start_date', task.start_date),
            'end_date': kwargs.get('end_date', task.end_date),
            'progress': kwargs.get('progress', task.progress),
            'dependencies': kwargs.get('dependencies', task.dependencies),
            'color': kwargs.get('color', task.color),
            'is_milestone': kwargs.get('is_milestone', task.is_milestone),
            'task_type': kwargs.get('task_type', task.task_type),
            'parent_task_id': kwargs.get('parent_task_id', task.parent_task_id),
            'duration': kwargs.get('duration', task.duration),
            'priority': kwargs.get('priority', task.priority),
            'status': kwargs.get('status', task.status),
            'estimated': kwargs.get('estimated', task.estimated),
            'shape': kwargs.get('shape', task.shape),
            'show_in_timeline': kwargs.get('show_in_timeline', task.show_in_timeline),
            # Advanced tab. Listed here for the reason the note below gives:
            # left out, editing any field would reset the deadline and the
            # constraint to their defaults, and undo would not carry them.
            'deadline': kwargs.get('deadline', task.deadline),
            'constraint_type': kwargs.get('constraint_type', task.constraint_type),
            'constraint_date': kwargs.get('constraint_date', task.constraint_date),
            # Advanced tab Task Type / Effort-Driven: same rule - omitting
            # them here would reset an edited task to Fixed Units, effort
            # driven and auto scheduled on any other change.
            'effort_type': kwargs.get('effort_type', task.effort_type),
            'effort_driven': kwargs.get('effort_driven', task.effort_driven),
            'manually_scheduled': kwargs.get(
                'manually_scheduled', task.manually_scheduled),
            'details': kwargs.get('details', task.details),
            'label': kwargs.get('label', task.label),
            # Every field the task carries has to be listed here, not just
            # the ones a caller is likely to change: the new task is built
            # from this dictionary alone, so anything left out is reset to
            # its default by any update at all. calendar_id and style were
            # both missing, which meant editing a task's name silently put
            # it back on the plan's calendar and stripped its formatting.
            'calendar_id': kwargs.get('calendar_id', task.calendar_id),
            'ignores_resource_calendars': kwargs.get(
                'ignores_resource_calendars',
                getattr(task, 'ignores_resource_calendars', False)),
            'style': kwargs.get('style', task.style),
            'resource_assignments': list(kwargs.get(
                'resource_assignments', task.resource_assignments)),
        }

        new_task = Task(**new_task_data)
        
        command = create_update_task_command(self.project, task_id, old_task, new_task)
        return self.manager.execute(command)

    def update_tasks(self, updates: Dict[str, dict],
                     label: str = "Update Tasks") -> bool:
        """
        Change several tasks at once, as one entry in the undo history.

        PARAMETERS:
        -----------
        updates : Dict[str, dict]
            The properties to change, by task ID - the same keyword
            arguments update_task takes, one set per task.
        label : str
            What to call the change in the undo history.

        RETURNS:
        --------
        bool
            True when anything was changed.

        DEVELOPMENT NOTES:
        ------------------
        This exists because calling update_task in a loop does not do what
        it looks like it does. Each call executes its own command, so
        marking forty rows produced forty entries and Undo put back one row
        per press - the caller had written the loop, said in its own
        comment that the result was a single entry, and been wrong.

        The commands are built here rather than executed as they are made,
        then run together as one; see CompoundCommand, which undoes them in
        reverse.
        """
        commands = []
        for task_id, changes in updates.items():
            task = self.project.get_task_by_id(task_id)
            if task is None:
                continue

            # The same copy update_task makes, and for the same reason: a
            # shallow copy shares the very DependencyList the live task
            # holds, so a later edit would rewrite this undo snapshot too
            old_task = copy.copy(task)
            old_task.dependencies = [copy.copy(d) for d in task.dependencies]

            new_task = copy.copy(task)
            new_task.dependencies = [copy.copy(d) for d in task.dependencies]
            for name, value in changes.items():
                setattr(new_task, name, value)

            commands.append(create_update_task_command(
                self.project, task_id, old_task, new_task))

        if not commands:
            return False

        return self.manager.execute(create_compound_command(commands, label))

    def run_as_command(self, apply: Callable[[], bool],
                       label: str = LABEL_CHANGE_TASKS) -> bool:
        """
        Run an action that rewrites the task list, as one undoable step.

        PARAMETERS:
        -----------
        apply : Callable[[], bool]
            The action. Returns False when it changed nothing, in which case
            nothing is added to the history.
        label : str
            What to call the change in the undo history.

        RETURNS:
        --------
        bool
            What apply returned: True when the action did something.

        DEVELOPMENT NOTES:
        ------------------
        For actions too broad to describe as a list of smaller commands -
        a paste, a cut, a renumbering - where the state before and after is
        the only honest description. See SnapshotCommand.
        """
        return self.manager.execute(
            create_snapshot_command(self.project, apply, label))

    def run_deliverable_as_command(self, apply: Callable[[], bool],
                                   label: str = LABEL_CHANGE_DELIVERABLES
                                   ) -> bool:
        """
        Run an action that rewrites the deliverables list, as one undoable step.

        PARAMETERS:
        -----------
        apply : Callable[[], bool]
            The action. Returns False when it changed nothing, in which case
            nothing is added to the history.
        label : str
            What to call the change in the undo history.

        RETURNS:
        --------
        bool
            What apply returned: True when the action did something.
        """
        return self.manager.execute(
            create_deliverable_snapshot_command(self.project, apply, label))

    def run_resource_as_command(self, apply: Callable[[], bool],
                                label: str = LABEL_CHANGE_RESOURCE_POOL
                                ) -> bool:
        """
        Run an action that rewrites the resource pool, as one undoable step.

        PARAMETERS:
        -----------
        apply : Callable[[], bool]
            The action. Returns False when it changed nothing, in which case
            nothing is added to the history.
        label : str
            What to call the change in the undo history.

        RETURNS:
        --------
        bool
            What apply returned: True when the action did something.
        """
        return self.manager.execute(
            create_resource_pool_snapshot_command(self.project, apply,
                                                  label))

    def record_resource_pool_change(self, before: dict,
                                    label: str = LABEL_CHANGE_RESOURCE_POOL
                                    ) -> bool:
        """
        Record a pool change that already happened, as one undoable step.

        PARAMETERS:
        -----------
        before : dict
            resource_repository.to_dict() taken before the change ran.
        label : str
            What to call the change in the undo history.

        RETURNS:
        --------
        bool
            True when the pool actually changed and an entry was made.

        DEVELOPMENT NOTES:
        ------------------
        For changes whose write is not separable from their trigger - the
        resource editor modals save through the repository themselves, so
        the undoable unit is what they did, not an action to run again.
        Executing the pre-seeded command re-applies the after state, which
        is the same state already in place.
        """
        after = self.project.resource_repository.to_dict()
        if before == after:
            return False
        command = create_resource_pool_snapshot_command(
            self.project, lambda: True, label)
        command._before = before
        command._after = after
        return self.manager.execute(command)

    def restructure_tasks(self, old_snapshot, new_snapshot,
                          label: str = LABEL_RESTRUCTURE_TASKS) -> bool:
        """
        Record a change to where tasks sit in the hierarchy.

        PARAMETERS:
        -----------
        old_snapshot, new_snapshot : tuple
            Project.structure_snapshot() from before and after the change.
        label : str
            What to call it in the undo history.

        RETURNS:
        --------
        bool
            True if successful, False otherwise.
        """
        command = create_restructure_tasks_command(
            self.project, old_snapshot, new_snapshot, label
        )
        return self.manager.execute(command)

    def reorder_tasks(self, old_order: List[Task], new_order: List[Task]) -> bool:
        """
        Record a change to the order of the project's tasks.

        PARAMETERS:
        -----------
        old_order : List[Task]
            The task list as it was before the move.
        new_order : List[Task]
            The task list after the move.

        RETURNS:
        --------
        bool
            True if successful, False otherwise.

        DEVELOPMENT NOTES:
        ------------------
        The caller has already reordered the project, so executing the
        command re-applies an order that is in place. That keeps this the
        same shape as the other tracker methods, and makes the redo path
        exercise exactly the code the first move did.
        """
        command = create_reorder_tasks_command(
            self.project, list(old_order), list(new_order)
        )
        return self.manager.execute(command)

    def update_project_name(self, new_name: str) -> bool:
        """
        Update the project name with undo support.
        
        PARAMETERS:
        -----------
        new_name : str
            The new project name
            
        RETURNS:
        --------
        bool
            True if successful, False otherwise
        """
        old_name = self.project.name
        command = create_update_project_name_command(self.project, old_name, new_name)
        return self.manager.execute(command)
    
    def undo(self) -> bool:
        """Undo the last action."""
        return self.manager.undo()
    
    def redo(self) -> bool:
        """Redo the last undone action."""
        return self.manager.redo()
    
    def can_undo(self) -> bool:
        """Check if undo is possible."""
        return self.manager.can_undo()
    
    def can_redo(self) -> bool:
        """Check if redo is possible."""
        return self.manager.can_redo()
    
    def clear(self):
        """Clear undo/redo history."""
        self.manager.clear()
