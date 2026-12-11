"""Pure display formatting and dual-screen quiz presentation.

No GPIO or I2C library is imported here. A concrete LCD driver can implement
CharacterDisplay after the backpack address and electrical interface are verified.
"""

from __future__ import annotations

import textwrap
from typing import Protocol, Sequence

LCD_COLUMNS = 20
LCD_ROWS = 4


class CharacterDisplay(Protocol):
    def write_line(self, row: int, text: str) -> None:
        """Write one zero-based row to a character display."""


class MemoryDisplay:
    """In-memory display useful for development and automated tests."""

    def __init__(self, columns: int = LCD_COLUMNS, rows: int = LCD_ROWS) -> None:
        self.columns = columns
        self.rows = rows
        self.lines = [" " * columns for _ in range(rows)]

    def write_line(self, row: int, text: str) -> None:
        if not 0 <= row < self.rows:
            raise IndexError("display row is out of range")
        self.lines[row] = str(text)[: self.columns].ljust(self.columns)

    def snapshot(self) -> tuple[str, ...]:
        return tuple(self.lines)


def fit_text_lines(text: str, *, width: int = LCD_COLUMNS, max_lines: int = LCD_ROWS) -> tuple[str, ...]:
    """Wrap text into fixed-width rows and pad rows to erase stale LCD characters."""
    if width < 1 or max_lines < 1:
        raise ValueError("width and max_lines must be positive")
    normalized = " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())
    wrapped = textwrap.wrap(normalized, width=width, break_long_words=True, break_on_hyphens=False)
    rows = wrapped[:max_lines]
    rows.extend([""] * (max_lines - len(rows)))
    return tuple(line[:width].ljust(width) for line in rows)


def render_question_screen(question: str, question_number: int, total_questions: int) -> tuple[str, ...]:
    if question_number < 1 or total_questions < 1 or question_number > total_questions:
        raise ValueError("question number must be within the quiz")
    heading = f"Q{question_number}/{total_questions}"[:LCD_COLUMNS].ljust(LCD_COLUMNS)
    return (heading, *fit_text_lines(question, width=LCD_COLUMNS, max_lines=LCD_ROWS - 1))


def render_options_screen(
    options: Sequence[str], selected_index: int = 0
) -> tuple[str, ...]:
    if len(options) > LCD_ROWS:
        raise ValueError("20x4 LCD supports at most four visible options")
    if options and not 0 <= selected_index < len(options):
        raise ValueError("selected option index is out of range")
    rows: list[str] = []
    for index, option in enumerate(options):
        marker = ">" if index == selected_index else " "
        label = chr(ord("A") + index)
        rows.append(f"{marker}{label}: {option}"[:LCD_COLUMNS].ljust(LCD_COLUMNS))
    rows.extend([" " * LCD_COLUMNS] * (LCD_ROWS - len(rows)))
    return tuple(rows)


class DualDisplayQuizPresenter:
    """Routes questions to LCD 1 and choices/selection to LCD 2."""

    def __init__(self, question_display: CharacterDisplay, options_display: CharacterDisplay) -> None:
        self.question_display = question_display
        self.options_display = options_display

    @staticmethod
    def _write(display: CharacterDisplay, lines: Sequence[str]) -> None:
        for row, line in enumerate(lines):
            display.write_line(row, line)

    def show_question(
        self, question: str, question_number: int, total_questions: int,
        options: Sequence[str], selected_index: int = 0,
    ) -> None:
        self._write(self.question_display, render_question_screen(question, question_number, total_questions))
        self._write(self.options_display, render_options_screen(options, selected_index))

    def show_feedback(self, message: str) -> None:
        self._write(self.question_display, fit_text_lines(message))
