"""
Mermaid Exporter for the Gantt Project Management Tool.

This module provides functionality to export projects to Mermaid Gantt chart format.

WHY THIS MODULE EXISTS:
======================
This module was separated from the mermaid_importer.py to follow the principle of
Single Responsibility. The original mermaid_importer.py contained both import and
export functionality, which made it less maintainable. By separating the exporter:

1. **Single Responsibility**: Each module has a single, clear purpose
   - mermaid_importer.py: Import Mermaid files
   - mermaid_exporter.py: Export to Mermaid format

2. **Clearer Dependencies**: Users can import only what they need
   - Need to import? Import from mermaid_importer
   - Need to export? Import from mermaid_exporter

3. **Easier Maintenance**: Changes to export logic don't affect import logic
   - Bug fixes can be targeted to the specific functionality
   - New export features can be added without touching import code

4. **Better Organization**: Follows the pattern established by other importers/exporters
   - gan_importer.py for GAN import
   - mpp_importer.py for MPP import
   - pdf_exporter.py for PDF export
   - png_exporter.py for PNG export

5. **Consistent API**: All exporters follow the same pattern
   - export_gantt_to_pdf(project, filepath, **options)
   - export_gantt_to_png(project, filepath, **options)
   - export_project_to_mermaid(project, filepath, **options)

RELATIONSHIP WITH mermaid_importer.py:
======================================
While this module is separate, it's designed to work seamlessly with
mermaid_importer.py. The two modules together provide complete Mermaid
support:

- mermaid_importer.py: Reads Mermaid Gantt charts -> Project objects
- mermaid_exporter.py: Writes Project objects -> Mermaid Gantt charts

This creates a round-trip capability where projects can be:
Project -> Mermaid -> Project -> Mermaid -> ...

DESIGN DECISIONS:
================
1. **Topological Sorting**: Tasks are sorted based on dependencies to ensure
   that dependencies are defined before the tasks that depend on them.
   This is crucial for the "after" syntax in Mermaid to work correctly.

2. **Task ID Generation**: Generates valid Mermaid IDs from task names or UUIDs
   - Converts special characters to underscores
   - Ensures uniqueness within the project
   - Maintains readability when possible

3. **Duration Calculation**: Automatically calculates task durations in days
   - For regular tasks: (end_date - start_date).days + 1
   - For milestones: Not applicable (single date)

4. **Dependency Handling**: Uses Mermaid's "after" syntax for dependencies
   - Only supports single dependencies per task in the "after" syntax
   - Multiple dependencies are still preserved in the project model
   - Falls back to explicit dates when dependencies can't be resolved

5. **Date Format**: Uses YYYY-MM-DD format which is the most common and
   human-readable Mermaid date format.

USAGE:
======
from gantt_app.utils.mermaid_exporter import export_project_to_mermaid

# Export a project to Mermaid format
success = export_project_to_mermaid(project, "/path/to/output.mmd")
if success:
    print("Export successful!")

# Get Mermaid content as a string (without saving to file)
from gantt_app.utils.mermaid_exporter import generate_mermaid_content
content = generate_mermaid_content(project)
print(content)
"""

import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set

from gantt_app.core.models import Project, Task
from gantt_app.utils.file_io import atomic_write
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


def _generate_task_id(task: Task, used_ids: Set[str]) -> str:
    """
    Generate a unique task ID for Mermaid export.
    
    Mermaid Gantt charts require unique IDs for each task/milestone.
    This function generates IDs that are:
    - Valid Mermaid identifiers (alphanumeric + underscores)
    - Unique within the project
    - As readable as possible
    
    PARAMETERS:
    -----------
    task : Task
        The task to generate an ID for
    used_ids : Set[str]
        Set of already-used IDs to ensure uniqueness
        
    RETURNS:
    --------
    str
        A unique, valid Mermaid task ID
        
    DEVELOPMENT NOTES:
    ------------------
    Mermaid IDs must contain only alphanumeric characters and underscores.
    We first try to use the task's existing ID (which might already be 
    a UUID or other valid identifier). If that's not valid or already used,
    we generate an ID from the task name.
    
    Examples:
    - "Task 1" -> "task_1"
    - "Design Phase" -> "design_phase"
    - If "design_phase" is taken -> "design_phase_2", "design_phase_3", etc.
    """
    # Try using the task's existing ID if it's valid and unique
    if task.id and task.id not in used_ids:
        # Make sure it's a valid Mermaid ID (alphanumeric and underscores)
        valid_id = re.sub(r'\W', '_', task.id, flags=re.ASCII)
        if valid_id and valid_id not in used_ids:
            used_ids.add(valid_id)
            return valid_id
    
    # Generate a new ID based on task name
    base_id = re.sub(r'\W', '_', task.name.lower(), flags=re.ASCII)
    if base_id and base_id not in used_ids:
        used_ids.add(base_id)
        return base_id
    
    # Add numeric suffix to make it unique
    counter = 1
    while f"{base_id}_{counter}" in used_ids:
        counter += 1
    
    task_id = f"{base_id}_{counter}"
    used_ids.add(task_id)
    return task_id


def _format_date(date: datetime) -> str:
    """
    Format datetime object as Mermaid date string.
    
    PARAMETERS:
    -----------
    date : datetime
        The datetime to format
        
    RETURNS:
    --------
    str
        Formatted date string in YYYY-MM-DD format
        
    DEVELOPMENT NOTES:
    ------------------
    Mermaid Gantt charts support multiple date formats, but YYYY-MM-DD is
    the most widely supported and human-readable. This is the format used
    by the Mermaid live editor and most documentation.
    """
    return date.strftime("%Y-%m-%d")


def _get_task_duration_days(task: Task) -> Optional[int]:
    """
    Get task duration in working days.

    PARAMETERS:
    -----------
    task : Task
        The task to get duration for

    RETURNS:
    --------
    Optional[int]
        Duration in working days, or None if not calculable

    DEVELOPMENT NOTES:
    ------------------
    For milestones, we return 0 since they represent a single point in time.
    For regular tasks, this is the working effort they hold - the same number
    Task.duration_days answers and the same number the importer reads a "5d"
    back as, so a plan exported and reimported keeps its lengths. Counting the
    calendar days instead wrote a task crossing a weekend out two days longer
    than it was.

    If the task has no end_date, we return None, and the caller should
    handle this case (typically by using a default duration of 1 day).
    """
    if task.is_milestone:
        return 0
    if task.end_date is None or task.start_date is None:
        return None
    return task.duration_days


def _sort_tasks_for_dependencies(project: Project) -> List[Task]:
    """
    Sort tasks to ensure dependencies are defined before dependent tasks.
    
    Uses topological sort to handle dependency chains properly.
    
    PARAMETERS:
    -----------
    project : Project
        The project containing tasks to sort
        
    RETURNS:
    --------
    List[Task]
        Tasks sorted such that dependencies come before dependent tasks
        
    DEVELOPMENT NOTES:
    ------------------
    This is a classic topological sort implementation. We recursively visit
    all dependencies of a task before visiting the task itself.
    
    This ensures that when we generate the Mermaid output, tasks that use
    the "after" syntax will reference tasks that have already been defined.
    
    Example:
    - Task B depends on Task A
    - Topological sort: [A, B]
    - Mermaid output: A is defined first, then B uses "after A"
    
    The algorithm also handles circular dependencies gracefully by
    tracking visited tasks and not revisiting them.
    """
    visited = set()
    in_progress: Set[str] = set()
    sorted_tasks = []

    # A depth-first walk with an explicit stack, like Project._schedule_order:
    # a dependency chain deeper than the recursion limit would overflow the
    # call stack, and a chain that loops would never return.
    for root in project.tasks:
        if root.id not in visited:
            _walk_dependency_tree(root, project, visited, in_progress,
                                  sorted_tasks)
    return sorted_tasks


def _walk_dependency_tree(root: Task, project: Project, visited: set,
                          in_progress: Set[str], sorted_tasks: List[Task]):
    """Depth-first dependency walk from one root, without recursion."""
    stack = [(root, False)]
    while stack:
        task, expanded = stack.pop()
        if expanded:
            in_progress.discard(task.id)
            if task.id not in visited:
                visited.add(task.id)
                sorted_tasks.append(task)
            continue
        if task.id in visited or task.id in in_progress:
            continue
        in_progress.add(task.id)
        stack.append((task, True))
        # Reversed so the stack visits the links in their written order.
        for dep_id in reversed(task.dependency_ids):
            dep_task = project.get_task_by_id(dep_id)
            if (dep_task is not None
                    and dep_task.id not in visited
                    and dep_task.id not in in_progress):
                stack.append((dep_task, False))


#: The marker on the comment line carrying what Mermaid cannot say.
#:
#: '%%' opens a comment in Mermaid, so every renderer ignores this line and
#: the chart is a plain, valid Mermaid chart. What travels in it is only the
#: part the syntax has nowhere to put: the work item types, the levels below
#: the one section a chart can show, the exact percentage behind "active",
#: the colours, and which kind of link a dependency is.
#:
#: Without it a plan exported and reimported came back flattened, untyped and
#: at nought per cent - the file said what Mermaid could draw and threw away
#: the rest of what the user had entered.
METADATA_MARKER = '%% pysimplepmt:'

#: Version of the metadata format, so a newer file can be recognised by an
#: older build rather than half-read.
METADATA_VERSION = 1


def _metadata_line(project: Project, tasks: List[Task],
                   id_to_mermaid_id: Dict[str, str]) -> str:
    """
    The comment carrying everything the chart itself cannot hold.

    PARAMETERS:
    -----------
    project : Project
        The plan being written.
    tasks : List[Task]
        Every task in it, containers included - a Phase has no task line of
        its own, only a section heading, so without this it could not be
        rebuilt at all.
    id_to_mermaid_id : Dict[str, str]
        The IDs used in the chart, so the metadata points at the same rows.

    RETURNS:
    --------
    str
        One '%%' line of JSON.
    """
    def reference(task_id: Optional[str]) -> Optional[str]:
        """A task ID as the chart writes it."""
        if task_id is None:
            return None
        return id_to_mermaid_id.get(task_id, task_id)

    entries = []
    for task in tasks:
        entry = {
            'id': reference(task.id),
            'name': task.name,
            'type': task.task_type,
            'parent': reference(task.parent_task_id),
        }
        if task.progress:
            entry['progress'] = task.progress
        if task.color:
            entry['color'] = task.color
        if task.priority:
            entry['priority'] = task.priority
        if task.status and task.status != 'Active':
            entry['status'] = task.status
            logger.debug("Exporting task %r with status %s", task.name,
                         task.status)

        links = [[reference(link.task_id), link.dep_type, link.hardness,
                  link.lag]
                 for link in task.dependencies
                 if reference(link.task_id) is not None]
        if links:
            entry['deps'] = links

        entries.append(entry)

    payload = {'version': METADATA_VERSION, 'tasks': entries}
    return METADATA_MARKER + json.dumps(payload, separators=(',', ':'),
                                        ensure_ascii=False)


def _progress_tag(task: Task) -> str:
    """
    The Mermaid tag saying how far along a task is, ready to prefix its ID.

    RETURNS:
    --------
    str
        "done, " for finished work, "active, " for work under way, and
        nothing at all for work not started.

    DEVELOPMENT NOTES:
    ------------------
    Mermaid has two states where the model has a percentage, so this is the
    most the chart itself can say - a task at 30% and one at 70% both render
    as active. The exact figure travels in the metadata comment instead, so
    what this application reads back is the number the user typed while what
    Mermaid renders is still right.
    """
    if task.effective_milestone:
        return ''
    if task.progress >= 100:
        return 'done, '
    if task.progress > 0:
        return 'active, '
    return ''


def _after_reproduces_the_start(task: Task, predecessor: Optional[Task],
                                project: Project) -> bool:
    """
    Whether "after <predecessor>" lands on the date the task actually has.

    DEVELOPMENT NOTES:
    ------------------
    "after X" is Mermaid's only link and it says one thing: start the day
    after X finishes. A Start-Start link, a Finish-Finish one, or any lag
    means something else, and writing "after" for them produced a chart on
    dates the plan never held - a task that starts alongside its predecessor
    came back starting after it had finished.

    So the chain is checked against the answer before it is used, the same
    way the spreadsheet export checks its WORKDAY formulas. Where it does not
    agree, the date itself is written and the link is simply not drawn -
    Mermaid has no way to draw it correctly.
    """
    if predecessor is None or task.start_date is None:
        return False

    link = task.get_dependency(predecessor.id)
    if link is None or link.dep_type != 'FS' or link.lag:
        return False

    finish = predecessor.end_date or predecessor.start_date
    if finish is None:
        return False

    expected = project.plan_calendar().get_next_working_day(finish + timedelta(days=1))
    return expected.date() == task.start_date.date()


def _section_task_for(task: Task, project: Project) -> Optional[Task]:
    """
    Get the summary task whose section a task belongs to.

    PARAMETERS:
    -----------
    task : Task
        The task being exported
    project : Project
        The project the task belongs to

    RETURNS:
    --------
    Optional[Task]
        The task's outermost summary ancestor, or None when the task sits at
        the root level.

    DEVELOPMENT NOTES:
    ------------------
    The ancestor is returned rather than its name so callers can group by
    identity. Grouping by name merged two distinct parents that happened to
    share one - readily produced by the XLSX importer, whose phase parents
    are named from free-text spreadsheet cells - and the merge was
    irreversible on the next import.

    Mermaid sections do not nest, so a hierarchy deeper than two levels
    collapses onto its top-level ancestor. The full parent chain is still
    preserved in the project's own JSON format.
    """
    ancestor = None
    current = task
    seen = {current.id}

    while current.parent_task_id:
        parent = project.get_task_by_id(current.parent_task_id)
        if parent is None or parent.id in seen:
            break
        seen.add(parent.id)
        ancestor = parent
        current = parent

    return ancestor


def _group_tasks_by_section(tasks: List[Task], project: Project,
                            summary_ids: Set[str]) -> List[Task]:
    """
    Reorder tasks so every section's members are contiguous.

    RETURNS:
    --------
    List[Task]
        The same tasks, grouped by section in order of first appearance and
        keeping the incoming (dependency-respecting) order inside each group.

    DEVELOPMENT NOTES:
    ------------------
    Without this, a topological order that interleaves sections would emit
    the same 'section' header several times.
    """
    groups: dict = {}
    order: List[Optional[str]] = []

    for task in tasks:
        if task.id in summary_ids:
            continue
        section = _section_task_for(task, project)
        # Key on identity, not name: two parents may share a name
        key = section.id if section is not None else None
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(task)

    grouped: List[Task] = []
    for key in order:
        grouped.extend(groups[key])
    return grouped


def generate_mermaid_content(project: Project,
                            include_date_format: bool = True,
                            mermaid_theme: Optional[str] = None,
                            font_size: Optional[int] = None) -> str:
    """
    Generate Mermaid Gantt chart content from a Project.

    This is the main content generation function. It creates a complete
    Mermaid Gantt chart string that can be saved to a file or used directly.

    PARAMETERS:
    -----------
    project : Project
        The project to export
    include_date_format : bool, optional
        Whether to include the dateFormat directive (default: True)
    mermaid_theme : Optional[str]
        A Mermaid theme name - 'default', 'base', 'dark', 'forest' or
        'neutral' - written into the init directive so a renderer draws the
        chart in it (https://mermaid.ai/open-source/config/theming.html).
    font_size : Optional[int]
        The text size in px, written as the themeVariables fontSize.
        
    RETURNS:
    --------
    str
        Complete Mermaid Gantt chart content as a string
        
    EXAMPLE:
    --------
    >>> from gantt_app.core.models import Project, Task
    >>> from gantt_app.utils.mermaid_exporter import generate_mermaid_content
    >>> from datetime import datetime, timedelta
    >>> 
    >>> project = Project(name="My Project")
    >>> start = datetime(2024, 1, 1)
    >>> project.add_task(Task.create_task("Task 1", start, start + timedelta(days=5)))
    >>> content = generate_mermaid_content(project)
    >>> print(content)
    gantt
        title My Project
        dateFormat  YYYY-MM-DD
        Task 1 :task_1, 2024-01-01, 6d
    """
    lines = _mermaid_document_header(project, include_date_format,
                                     mermaid_theme, font_size)
    id_to_mermaid_id = {
        task.id: mermaid_id
        for task, mermaid_id in _mermaid_task_ids(project)
    }

    # What the chart cannot say, on a line every renderer treats as a
    # comment. Written before the rows so a reader of the file meets it
    # first and can see the chart is carrying more than it draws.
    lines.append("    " + _metadata_line(project, list(project.tasks),
                                         id_to_mermaid_id))
    
    # Sort tasks topologically based on dependencies
    sorted_tasks = _sort_tasks_for_dependencies(project)

    # Summary tasks are written as Mermaid sections rather than as tasks:
    # a section is exactly the grouping they represent, and emitting them as
    # ordinary tasks would flatten the hierarchy on the next import.
    summary_ids = project.get_summary_task_ids()
    sorted_tasks = _group_tasks_by_section(sorted_tasks, project, summary_ids)
    current_section_id = object()  # sentinel: no section emitted yet

    # Track which tasks have been defined
    defined_task_ids = set()

    for task in sorted_tasks:
        section = _section_task_for(task, project)
        section_id = section.id if section is not None else None
        if section_id != current_section_id:
            if section is not None:
                lines.append(f"    section {section.name}")
            current_section_id = section_id

        lines.append(_mermaid_task_line(
            task, project, defined_task_ids, summary_ids, id_to_mermaid_id))

        # Mark this task as defined
        defined_task_ids.add(task.id)
    
    return "\n".join(lines)


def _mermaid_document_header(project: Project, include_date_format: bool,
                             mermaid_theme: Optional[str],
                             font_size: Optional[int]) -> List[str]:
    """The init, chart, title and date-format lines of a Mermaid document."""
    lines = []
    # The init directive tells a renderer which theme and text size to draw
    # with; it has to sit ahead of the 'gantt' keyword to be read.
    init: Dict[str, object] = {}
    if mermaid_theme:
        init['theme'] = str(mermaid_theme).lower()
    if font_size:
        init['themeVariables'] = {'fontSize': f'{int(font_size)}px'}
    if init:
        lines.append(f"%%{{init: {json.dumps(init)}}}%%")

    lines.append("gantt")
    if project.name:
        lines.append(f"    title {project.name}")
    if include_date_format:
        lines.append("    dateFormat  YYYY-MM-DD")
    return lines


def _mermaid_task_ids(project: Project):
    """Unique Mermaid ids for every task, in project order."""
    used_ids = set()
    for task in project.tasks:
        mermaid_id = _generate_task_id(task, used_ids)
        yield task, mermaid_id


def _mermaid_task_line(task: Task, project: Project, defined_task_ids: set,
                       summary_ids: set, id_to_mermaid_id) -> str:
    """One task or milestone row in Mermaid syntax."""
    mermaid_id = id_to_mermaid_id[task.id]

    # Get dependencies that have already been defined
    valid_deps = [dep_id for dep_id in task.dependency_ids
                  if dep_id in defined_task_ids and dep_id not in summary_ids]

    # "after X" means the day after X finishes, and nothing else. Used
    # for a link that does not mean that - a Start-Start one, or one
    # carrying a lag - it writes a date the plan never had. The start is
    # written out instead wherever the chain would not reproduce it; see
    # _after_reproduces_the_start.
    follows = None
    if len(valid_deps) == 1:
        predecessor = project.get_task_by_id(valid_deps[0])
        if _after_reproduces_the_start(task, predecessor, project):
            follows = id_to_mermaid_id.get(valid_deps[0], valid_deps[0])

    when = f"after {follows}" if follows else _format_date(task.start_date)
    tags = _progress_tag(task)

    if task.is_milestone:
        return f"    milestone {task.name} :{tags}{mermaid_id}, {when}"
    duration_days = _get_task_duration_days(task)
    if duration_days is None or duration_days <= 0:
        duration_days = 1
    return f"    {task.name} :{tags}{mermaid_id}, {when}, {duration_days}d"


def export_project_to_mermaid(project: Project, filepath: str,
                              include_date_format: bool = True,
                              mermaid_theme: Optional[str] = None,
                              font_size: Optional[int] = None) -> bool:
    """
    Export a Project to Mermaid Gantt chart format.
    
    This is the main public function for Mermaid export. It generates the
    Mermaid content and saves it to a file.
    
    PARAMETERS:
    -----------
    project : Project
        The project to export
    filepath : str
        Path where the Mermaid file should be saved
    include_date_format : bool, optional
        Whether to include the dateFormat directive (default: True)
    mermaid_theme : Optional[str]
        A Mermaid theme name for the init directive; see
        generate_mermaid_content.
    font_size : Optional[int]
        The text size in px for the init directive.
        
    RETURNS:
    --------
    bool
        True if export was successful, False otherwise
        
    EXAMPLE:
    --------
    >>> from gantt_app.core.models import Project, Task
    >>> from gantt_app.utils.mermaid_exporter import export_project_to_mermaid
    >>> from datetime import datetime, timedelta
    >>> 
    >>> project = Project(name="My Project")
    >>> start = datetime(2024, 1, 1)
    >>> project.add_task(Task.create_task("Task 1", start, start + timedelta(days=5)))
    >>> export_project_to_mermaid(project, "/path/to/output.mmd")
    True
        
    DEVELOPMENT NOTES:
    ------------------
    This function:
    1. Generates the Mermaid content using generate_mermaid_content()
    2. Creates parent directories if they don't exist
    3. Writes the content to the specified file with UTF-8 encoding
    4. Handles any errors gracefully and returns False on failure
    
    The Mermaid format is a text-based format that is human-readable and
    can be rendered by any Mermaid-compatible renderer (GitHub, GitLab,
    VS Code with Mermaid plugin, etc.).
    """
    try:
        def write(temp_path):
            content = generate_mermaid_content(
                project, include_date_format, mermaid_theme, font_size)
            with open(temp_path, 'w', encoding='utf-8') as f:
                f.write(content)
        atomic_write(filepath, write)
        logger.info("Exported %r to %s", project.name, filepath)
        return True

    except Exception:
        logger.exception("Could not export %r to %s", project.name, filepath)
        return False
