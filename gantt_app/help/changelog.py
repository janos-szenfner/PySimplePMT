"""
The Changelog window: the project's CHANGELOG.md, read like the Help guide.

WHY THIS MODULE EXISTS:
======================
About > Changelog opens the same scrolling, searchable reference the Help
guide uses, so a reader sees what changed release by release without leaving
the application or opening a file. The single source of truth is the
repository's CHANGELOG.md; this module reads it and turns each `## version`
heading and its bullets into the (heading, paragraphs) sections a
ReferenceWindow renders.

The file is bundled into the packaged build (see packaging/pysimplepmt.spec),
and the reader tries a handful of locations so it is found both from a source
checkout and from a frozen app.
"""

import re
import sys
from pathlib import Path

from gantt_app.help.reference import ReferenceWindow
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


CHANGELOG_FILENAME = 'CHANGELOG.md'


def _changelog_path_candidates():
    """Where CHANGELOG.md might be, source checkout or frozen app first."""
    here = Path(__file__).resolve()
    candidates = [here.parents[2] / CHANGELOG_FILENAME]      # repo root in dev
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        candidates.append(Path(meipass) / CHANGELOG_FILENAME)
        candidates.append(Path(meipass) / 'gantt_app' / CHANGELOG_FILENAME)
    candidates.append(here.parent.parent / CHANGELOG_FILENAME)
    return candidates


def _read_changelog_text() -> str:
    """The changelog markdown, or a short note when it cannot be found."""
    for path in _changelog_path_candidates():
        try:
            if path.is_file():
                return path.read_text(encoding='utf-8')
        except OSError:
            continue
    logger.info("CHANGELOG.md not found in any known location")
    return ("# Changelog\n\n## Unavailable\n"
            "- The changelog file could not be found.")


def _clean(text: str) -> str:
    """Plain text from a line of markdown: no bold marks, no code ticks."""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = text.replace('`', '')
    return re.sub(r'\s+', ' ', text).strip()


class _ChangelogParser:
    """The mutable state while markdown lines become changelog sections."""

    def __init__(self):
        self.sections = []
        self.heading = None
        self.paragraphs = []
        self.current = None

    def flush_paragraph(self):
        """Finish the wrapped bullet or paragraph being collected."""
        if self.current is None:
            return
        cleaned = _clean(' '.join(self.current))
        if cleaned:
            self.paragraphs.append(f"• {cleaned}")
        self.current = None

    def flush_section(self):
        """Finish the section being collected."""
        self.flush_paragraph()
        if self.heading is not None:
            self.sections.append((self.heading, self.paragraphs))
        self.paragraphs = []

    def feed(self, raw: str):
        """Read one markdown line into the parser state."""
        line = raw.rstrip()
        stripped = line.strip()
        if line.startswith('## '):
            self.flush_section()
            self.heading = line[3:].strip()
        elif line.startswith('# '):
            return
        elif not stripped:
            self.flush_paragraph()
        elif stripped.startswith('- '):
            self.flush_paragraph()
            self.current = [stripped[2:].strip()]
        elif self.current is None:
            self.current = [stripped]
        else:
            self.current.append(stripped)


def parse_changelog(text: str) -> tuple:
    """
    Turn CHANGELOG.md into (heading, [paragraph, ...]) sections.

    Each ``## `` line starts a section; its bullets become paragraphs, each
    prefixed with a bullet dot, and a bullet wrapped over several lines is
    rejoined. The top ``# Changelog`` title is dropped.
    """
    parser = _ChangelogParser()
    for raw in text.splitlines():
        parser.feed(raw)
    parser.flush_section()
    sections = parser.sections or [("Changelog", ["The changelog is empty."])]
    return tuple(sections)


#: Parsed once at import, the way the Help guide's sections are module-level.
CHANGELOG_SECTIONS = parse_changelog(_read_changelog_text())


class ChangelogWindow(ReferenceWindow):
    """The changelog, opened from About > Changelog and read like the guide."""

    WINDOW_TITLE = "Changelog"
    WINDOW_GEOMETRY = "820x720"
    MINIMUM_SIZE = (560, 400)
    SECTIONS = CHANGELOG_SECTIONS
    SEARCHABLE = True

    #: Its own instance, so the changelog and the guide can be open together.
    _open_window = None


def show_changelog(master=None):
    """Open the Changelog window, or raise the copy already open."""
    logger.info("Showing the Changelog (%d entries)", len(CHANGELOG_SECTIONS))
    return ChangelogWindow.show(master)
