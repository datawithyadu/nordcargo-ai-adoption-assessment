"""Tests for the demo page. Run: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app
import extract


class Page(unittest.TestCase):
    def test_every_example_opens_without_calling_the_ai(self):
        with mock.patch.object(extract.anthropic, "Anthropic") as client, \
                mock.patch.object(extract, "call_ollama") as local:
            page = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
            for case in app.EXAMPLES:
                page.radio[0].set_value(case).run()
                self.assertEqual(list(page.exception), [], case)
                self.assertEqual(len(page.table), len(app.GROUPS), case)
        client.assert_not_called()
        local.assert_not_called()

    def test_what_each_example_must_show(self):
        page = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        expected = {"E20": ("success", "60 → 80"), "E12": ("warning", "Contradiction in Pieces"),
                    "E34": ("warning", "Missing:** Loading"), "E40": ("error", "remove the dangerous goods flag")}
        for case, (kind, text) in expected.items():
            page.radio[0].set_value(case).run()
            self.assertTrue(any(text in box.value for box in getattr(page, kind)), case)


class Helpers(unittest.TestCase):
    def test_every_field_has_a_label(self):
        for case in app.EXAMPLES:
            self.assertEqual(set(app.load_record(case)["fields"]), set(app.LABELS) - {"laycan"})

    def test_email_cannot_inject_html(self):
        text = app.highlight("<script>x</script> 3 frames\nfor presses", [("3 frames for presses", "#fff")])
        self.assertNotIn("<script>", text)
        self.assertIn("<mark", text)

    def test_contradiction_is_shown_as_open(self):
        rows = {r["Field"]: r["Value"] for r in app.field_rows(app.load_record("E12"), app.GROUPS["Cargo"])}
        self.assertEqual(rows["Pieces"], "⚠ contradictory")


if __name__ == "__main__":
    unittest.main()
