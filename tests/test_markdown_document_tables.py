"""Tests for table parsing in MarkdownDocument: interrupted tables fail instead of losing rows.

Before 4.0.0 a table interrupted between its rows (blank line, HTML comment, text line)
silently lost every row after the interruption: a single row was dropped as a header-only
table, several rows became a second table under the same heading that
create_table_dictionary() discarded with a warning.
"""

from pathlib import Path
from typing import List

import pytest

from basic_framework import MarkdownDocument

HEADER = "| id | name |\n|----|------|\n"


def _load(text: str) -> MarkdownDocument:
    doc = MarkdownDocument()
    doc.load_from_string(text)
    return doc


def _ids(doc: MarkdownDocument, table: str) -> List[str]:
    container = doc.create_table_dictionary()[table]
    ids: List[str] = []
    iterator = container.create_iterator()
    while not iterator.is_empty():
        ids.append(str(iterator.value("id")))
        iterator.pp()
    return ids


class TestWellFormedTables:

    def test_table_loads(self) -> None:
        doc = _load("## items\n\n" + HEADER + "| 001 | a |\n| 002 | b |\n")
        assert _ids(doc, "items") == ["001", "002"]

    def test_table_without_leading_pipes_still_loads(self) -> None:
        # Unchanged since before 4.0.0: a table start needs at least two pipes
        doc = _load("## items\n\nid | name | kind\n---|---|---\n001 | a | x\n")
        assert _ids(doc, "items") == ["001"]

    def test_header_and_separator_without_rows_create_no_table(self) -> None:
        doc = _load("## items\n\n" + HEADER + "\nText below.\n")
        assert doc.create_table_dictionary() == {}

    def test_several_headings_each_with_a_table(self) -> None:
        doc = _load("## a\n\n" + HEADER + "| 001 | x |\n\n## b\n\n" + HEADER + "| 002 | y |\n")
        assert _ids(doc, "a") == ["001"]
        assert _ids(doc, "b") == ["002"]


class TestInterruptedTables:

    def test_blank_line_with_several_rows_after_raises(self) -> None:
        text = "## items\n\n" + HEADER + "| 001 | a |\n\n| 002 | b |\n| 003 | c |\n"
        with pytest.raises(ValueError, match=r"Zeile 7: Tabellenzeile ohne Tabellenkopf"):
            _load(text)

    def test_blank_line_with_one_row_after_raises(self) -> None:
        text = "## items\n\n" + HEADER + "| 001 | a |\n\n| 002 | b |\n"
        with pytest.raises(ValueError, match=r"Zeile 7: Tabellenzeile ohne Tabellenkopf"):
            _load(text)

    def test_comment_between_rows_raises(self) -> None:
        text = "## items\n\n" + HEADER + "| 001 | a |\n<!-- disabled:\n| 002 | b |\n-->\n| 003 | c |\n"
        with pytest.raises(ValueError, match=r"Zeile 9: Tabellenzeile ohne Tabellenkopf"):
            _load(text)

    def test_text_line_between_rows_raises(self) -> None:
        text = "## items\n\n" + HEADER + "| 001 | a |\nsome text\n| 002 | b |\n"
        with pytest.raises(ValueError, match=r"Zeile 7: Tabellenzeile ohne Tabellenkopf"):
            _load(text)

    def test_message_names_the_file(self, tmp_path: Path) -> None:
        path = tmp_path / "model.md"
        path.write_text("## items\n\n" + HEADER + "| 001 | a |\n\n| 002 | b |\n", encoding="utf-8")
        doc = MarkdownDocument()
        with pytest.raises(ValueError, match="model.md', Zeile 7"):
            doc.load_from_file(str(path))


class TestSecondTableUnderOneHeading:

    def test_two_complete_tables_under_one_heading_raise(self) -> None:
        doc = _load("## items\n\n" + HEADER + "| 001 | a |\n\n" + HEADER + "| 002 | b |\n")
        with pytest.raises(ValueError, match="Zeile 7: Unter der Ueberschrift 'items' steht eine weitere Tabelle"):
            doc.create_table_dictionary()


class TestTableWithoutHeading:

    def test_table_above_the_first_heading_raises(self) -> None:
        doc = _load(HEADER + "| 001 | a |\n\n## items\n\nText.\n")
        with pytest.raises(ValueError, match="Zeile 1: Tabelle ohne Ueberschrift"):
            doc.create_table_dictionary()

    def test_table_below_the_title_heading_is_named_after_it(self) -> None:
        doc = _load("# items\n\n" + HEADER + "| 001 | a |\n")
        assert _ids(doc, "items") == ["001"]


class TestHtmlComments:

    def test_table_row_inside_a_comment_below_the_table_is_ignored(self) -> None:
        text = (
            "## items\n\n" + HEADER + "| 001 | a |\n| 002 | b |\n\n"
            "<!-- deactivated until its resolver exists:\n| 003 | c |\n-->\n\n## notes\n\nText.\n"
        )
        assert _ids(_load(text), "items") == ["001", "002"]

    def test_single_line_comment_is_ignored(self) -> None:
        text = "## items\n\n<!-- a note -->\n" + HEADER + "| 001 | a |\n"
        assert _ids(_load(text), "items") == ["001"]

    def test_unclosed_comment_raises(self) -> None:
        with pytest.raises(ValueError, match=r"Zeile 3: HTML-Kommentar"):
            _load("## items\n\n<!-- never closed\n" + HEADER + "| 001 | a |\n")

    def test_comment_markers_in_a_code_block_are_code(self) -> None:
        text = "## items\n\n```\n<!-- not a comment\n| x | y |\n```\n\n" + HEADER + "| 001 | a |\n"
        assert _ids(_load(text), "items") == ["001"]


class TestTextWithPipes:

    def test_prose_with_pipes_stays_text(self) -> None:
        doc = _load("## notes\n\nchoose a | b | c as needed\nmore text\n")
        assert doc.create_table_dictionary() == {}
        node = doc.find_node_by_title("notes")
        assert node is not None
        assert "choose a | b | c as needed" in node.m_Leafs["content"]
