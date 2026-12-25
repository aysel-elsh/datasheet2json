"""Spec tables that run onto the next page."""

import pytest
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from datasheet2json import extract

GRID = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("FONTSIZE", (0, 0), (-1, -1), 8)])
HEADER = ["SYMBOL", "PARAMETER", "TEST CONDITIONS", "MIN", "TYP", "MAX", "UNIT"]
WIDTHS = [50, 110, 110, 40, 40, 40, 40]
ROWS = 70  # long enough to cross two page breaks after the spacer


def _rows():
    return [[f"V{k}", f"Parameter {k}", f"IOUT = {k} mA", f"{k / 10:.1f}", "", f"{k + 5}", "V"] for k in range(ROWS)]


def _build(path, story):
    SimpleDocTemplate(str(path), pagesize=letter).build(story)
    return path


def _long_table_story(repeat_header):
    ss = getSampleStyleSheet()
    return [
        Paragraph("ABC5678 Buck Converter", ss["Title"]),
        Spacer(1, 300),
        Paragraph("7.5 Electrical Characteristics", ss["Heading2"]),
        Table([HEADER, *_rows()], colWidths=WIDTHS, style=GRID, repeatRows=1 if repeat_header else 0),
    ]


@pytest.fixture(scope="module", params=[False, True], ids=["no-repeated-header", "repeated-header"])
def long_table(request, tmp_path_factory):
    path = tmp_path_factory.mktemp("pdf") / "ABC5678.pdf"
    return extract(_build(path, _long_table_story(request.param)))


def test_every_row_is_kept(long_table):
    assert len(long_table.tables) == 1
    t = long_table.tables[0]
    assert t.section == "Electrical Characteristics"
    assert t.pages == [1, 2, 3]
    assert [s.symbol for s in t.specs] == [f"V{k}" for k in range(ROWS)]


def test_continued_rows_keep_their_columns(long_table):
    for k, s in enumerate(long_table.tables[0].specs):
        assert (s.parameter, s.conditions, s.max, s.unit) == (f"Parameter {k}", f"IOUT = {k} mA", f"{k + 5}", "V")
        assert s.numbers()["max"] == k + 5


def test_pages_listed_in_json(long_table):
    d = long_table.tables[0].to_dict()
    assert d["page"] == 1 and d["pages"] == [1, 2, 3]


def test_a_different_table_on_the_next_page_is_not_merged(tmp_path):
    # a narrower, headerless table at the top of page 2 is not a continuation
    ss = getSampleStyleSheet()
    story = [
        Paragraph("7.5 Electrical Characteristics", ss["Heading2"]),
        Table([HEADER, *_rows()[:5]], colWidths=WIDTHS, style=GRID),
        PageBreak(),
        Table([["V9", "Something else", "1", "2", "V"]], colWidths=[50, 110, 40, 40, 40], style=GRID),
    ]
    ds = extract(_build(tmp_path / "two.pdf", story))
    assert len(ds.tables) == 1
    assert len(ds.tables[0].specs) == 5
    assert ds.tables[0].pages == [1]


def test_a_text_table_of_the_same_width_is_not_merged(tmp_path):
    ss = getSampleStyleSheet()
    words = [["A", "Pin one", "Input", "see", "note", "one", "x"], ["B", "Pin two", "Output", "see", "note", "two", "y"]]
    story = [
        Paragraph("7.5 Electrical Characteristics", ss["Heading2"]),
        Table([HEADER, *_rows()[:5]], colWidths=WIDTHS, style=GRID),
        PageBreak(),
        Table(words, colWidths=WIDTHS, style=GRID),
    ]
    ds = extract(_build(tmp_path / "text.pdf", story))
    assert [len(t.specs) for t in ds.tables] == [5]
