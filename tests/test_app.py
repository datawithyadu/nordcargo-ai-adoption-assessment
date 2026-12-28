"""Tests for the demo page. Run: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import app
import extract
from test_extract import ANSWERS, reply_for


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


class OwnEmail(unittest.TestCase):
    """The AI is replaced by a stand-in, and the real key is never loaded."""

    def open(self, key="test", address="localhost"):
        env = mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": key})
        self.ask = mock.Mock(side_effect=self.answer)
        real = app.st.get_option
        for patch in (env, mock.patch.object(extract, "load_env"), mock.patch.object(extract, "ask_api", self.ask),
                      mock.patch.object(extract.anthropic, "Anthropic"),
                      mock.patch.object(app.st, "get_option",
                                        lambda name: address if name == "server.address" else real(name))):
            patch.start()
            self.addCleanup(patch.stop)
        page = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        page.radio[0].set_value(app.OWN).run()
        self.assertEqual(list(page.exception), [])
        return page

    def answer(self, text, client):
        usage = {"model": "stand-in", "seconds": 1.0, "cost_usd": 0.05}
        return reply_for(self.case), None, {}, usage

    def send(self, page, text, confirmed=True):
        page.text_area[0].set_value(text)
        page.checkbox[0].set_value(confirmed)
        page.button[0].click().run()
        self.assertEqual(list(page.exception), [])

    def test_one_click_sends_once(self):
        self.case = "E02"
        page = self.open()
        self.ask.assert_not_called()
        self.send(page, extract.read_enquiry("E02"))
        self.assertEqual(self.ask.call_count, 1)
        self.assertTrue(any("Missing:** Laycan from" in w.value for w in page.warning))
        page.run()  # opening the page again must not pay again
        self.assertEqual(self.ask.call_count, 1)
        self.assertEqual(len(page.table), len(app.GROUPS))

    def test_several_cargoes(self):
        self.case = "E26"
        page = self.open()
        self.send(page, extract.read_enquiry("E26"))
        self.assertEqual(len(page.table), len(app.GROUPS))

    def test_nothing_is_sent_without_a_good_reason(self):
        self.case = "E02"
        page = self.open()
        for text, confirmed in ((" ", True), ("one pump", False), ("Subject: x\nAttachment: a.xlsx\n\none pump", True)):
            self.send(page, text, confirmed)
            self.assertEqual(len(page.error), 1, text)
        self.ask.assert_not_called()

    def test_limit_per_session(self):
        self.case = "E02"
        page = self.open()
        for _ in range(app.MAX_TRIES):
            self.assertFalse(page.button[0].disabled)
            self.send(page, extract.read_enquiry("E02"))
        page.run()
        self.assertEqual(self.ask.call_count, app.MAX_TRIES)
        self.assertTrue(page.button[0].disabled)

    def test_off_without_key_or_when_online(self):
        for key, address in (("", "localhost"), ("test", "0.0.0.0"), ("test", None)):
            page = self.open(key, address)
            self.assertTrue(page.button[0].disabled, (key, address))

    def test_api_problem_is_explained(self):
        page = self.open()
        self.ask.side_effect = extract.anthropic.APIConnectionError(request=mock.Mock())
        self.send(page, "one pump")
        self.assertIn("No connection", page.error[0].value)


class Helpers(unittest.TestCase):
    def test_text_from_an_email_is_not_formatting(self):
        self.assertEqual(app.plain("![x](http://a.b) $1"), r"\!\[x\]\(http\://a\.b\) \$1")

    def test_rows_for_several_cargoes(self):
        record = extract.build_record("E26", extract.read_enquiry("E26"), reply_for("E26"))
        rows = {r["Field"]: r["Value"] for r in app.field_rows(record, app.GROUPS["Cargo"])}
        first, second = (x["cargo_name"] for x in ANSWERS["E26"]["expected"]["cargo_lines"])
        self.assertEqual((rows[f"Pieces, {first}"], rows[f"Pieces, {second}"]), ("3", "2"))
        self.assertEqual(rows[f"Dangerous goods, {second}"], "No")
        totals = {r["Field"]: r["Value"] for r in app.field_rows(record, app.GROUPS["Calculated by code"])}
        self.assertEqual(totals["Total weight (t), all cargoes"], "430")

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
