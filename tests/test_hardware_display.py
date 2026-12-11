from backend.app.hardware.display import (
    DualDisplayQuizPresenter,
    MemoryDisplay,
    fit_text_lines,
    render_options_screen,
    render_question_screen,
)


def test_question_is_wrapped_to_four_by_twenty():
    lines = render_question_screen("What is the basic unit of life?", 2, 10)
    assert len(lines) == 4
    assert all(len(line) == 20 for line in lines)
    assert lines[0].strip() == "Q2/10"
    # LCD rows are padded to 20 columns; normalize padding before checking wrapping.
    assert "basic unit" in " ".join(" ".join(lines[1:]).split())


def test_options_show_selected_marker_and_pad_unused_rows():
    lines = render_options_screen(["Atom", "Cell", "Tissue", "Organ"], 1)
    assert len(lines) == 4
    assert all(len(line) == 20 for line in lines)
    assert lines[1].startswith(">B: Cell")


def test_empty_options_render_blank_screen():
    assert render_options_screen([]) == (" " * 20,) * 4


def test_dual_display_routes_question_and_options_separately():
    questions, options = MemoryDisplay(), MemoryDisplay()
    presenter = DualDisplayQuizPresenter(questions, options)
    presenter.show_question("Choose the correct answer", 1, 10, ["A", "B", "C", "D"], 2)
    assert questions.snapshot()[0].strip() == "Q1/10"
    assert "Choose" in " ".join(questions.snapshot())
    assert options.snapshot()[2].startswith(">C:")


def test_text_formatter_rejects_invalid_dimensions():
    try:
        fit_text_lines("test", width=0)
    except ValueError:
        pass
    else:
        raise AssertionError("expected invalid width to fail")
