"""Tests for extract.py. The model is not called: a stand-in answers.

Run: python -m unittest discover tests
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import evaluate as ev
import extract as ex

ANSWERS = ev.load_answers()


def reply_for(case):
    """The reply of a perfect AI: every stated value, quoted with a line of the email."""
    lines = [x for x in ex.read_enquiry(case).splitlines() if x.strip()]
    facts = []
    for field in ex.STATED:
        value = ANSWERS[case]["expected"][field]
        if value is not None:
            text = {True: "yes", False: "no"}[value] if isinstance(value, bool) else str(value)
            quote = next(x for x in lines if ex.COUNT.search(x)) if field == "pieces" else lines[0]
            facts.append({"field": field, "quote": quote, "value": text})
    return {"facts": facts, "urgent": False, "urgency_reason": "", "referenced_enquiries": []}


def fake_ollama(reply, done_reason="stop", seen=None, tokens=2000):
    def call(path, body=None):
        if path == "/api/tags":
            return {"models": [{"name": ex.MODEL, "digest": "0123456789abcdef"}]}
        if seen is not None:
            seen.append(body)
        return {"message": {"content": reply if isinstance(reply, str) else json.dumps(reply)},
                "done_reason": done_reason, "prompt_eval_count": tokens, "eval_count": 1000,
                "total_duration": 2_500_000_000}
    return call


def build(case, change=None):
    reply = reply_for(case)
    if change:
        change(reply)
    return ex.build_record(case, ex.read_enquiry(case), reply)


def set_fact(field, **new):
    def change(reply):
        next(f for f in reply["facts"] if f["field"] == field).update(new)
    return change


class Records(unittest.TestCase):
    def test_perfect_reply_scores_full_marks(self):
        with tempfile.TemporaryDirectory() as folder:
            for case in ex.READY:
                Path(folder, case + ".json").write_text(json.dumps(build(case)), encoding="utf-8")
            score = ev.evaluate(folder, list(ex.READY))
        self.assertEqual(score.errors, [])
        self.assertEqual(score.exit_code(), 0)

    def test_invented_quote_is_left_out(self):
        record = build("E01", set_fact("pieces", quote="exactly 3 pieces of cargo"))
        self.assertIsNone(record["fields"]["pieces"])
        self.assertIsNone(record["fields"]["total_weight_t"])
        self.assertEqual(record["missing_fields"], ["pieces"])
        self.assertIn("quote is not in the enquiry", record["notes"])

    def test_count_needs_a_number_in_the_quote(self):
        record = build("E05", lambda r: r["facts"].append({"field": "pieces", "quote": "Each coil", "value": "1"}))
        self.assertIsNone(record["fields"]["pieces"])
        self.assertIsNone(record["fields"]["total_freight_tons"])
        self.assertIn("pieces", record["missing_fields"])
        for quote in ("3 press frames", "one power transformer", "bought a lovely yacht", "Forty coils", "sixteen"):
            self.assertTrue(ex.COUNT.search(quote), quote)
        for quote in ("Each coil", "per piece", "steel coils", "the unit", "weight"):
            self.assertFalse(ex.COUNT.search(quote), quote)

    def test_schema_covers_every_field_once(self):
        options = ex.SCHEMA["properties"]["facts"]["items"]["anyOf"]
        fields = [f for o in options for f in o["properties"]["field"]["enum"]]
        self.assertEqual(sorted(fields), sorted(ex.STATED))
        for option in options:
            for field in option["properties"]["field"]["enum"]:
                for value in option["properties"]["value"].get("enum", []):
                    ex.convert(field, value)

    def test_wrong_format_is_left_out(self):
        for field, value in (("length_m", "7,5"), ("length_m", "nan"), ("length_m", "-2"), ("pieces", "2.5"),
                             ("laycan_start", "25 March"), ("incoterm", "DDP"), ("stackable", "maybe"),
                             ("cargo_name", " ")):
            self.assertIsNone(build("E01", set_fact(field, value=value))["fields"][field], (field, value))

    def test_two_values_are_a_conflict(self):
        def change(reply):
            fact = next(f for f in reply["facts"] if f["field"] == "pieces")
            reply["facts"].append({**fact, "value": "1"})
        record = build("E01", change)
        self.assertIsNone(record["fields"]["pieces"])
        self.assertEqual(record["missing_fields"], [])
        self.assertEqual([v["value"] for v in record["flags"][0]["values"]], [3, 1])
        self.assertIn("the number of pieces: your enquiry says both", record["missing_details_request"])

    def test_same_value_twice_is_no_conflict(self):
        self.assertEqual(build("E01", lambda r: r["facts"].append(dict(r["facts"][1])))["flags"], [])

    def test_request_asks_only_for_what_is_missing(self):
        self.assertIsNone(build("E01")["missing_details_request"])
        text = build("E02")["missing_details_request"]
        self.assertEqual([x for x in text.splitlines() if x.startswith("- ")], ["- the laycan"])

    def test_urgency(self):
        record = build("E01", lambda r: r.update(urgent=True, urgency_reason="Site is waiting"))
        self.assertEqual(record["priority"]["level"], "urgent")
        self.assertEqual(record["priority"]["reason"], "Site is waiting")


class Calls(unittest.TestCase):
    def run_case(self, *args, **kwargs):
        with tempfile.TemporaryDirectory() as folder, mock.patch("builtins.print"):
            failures = ex.run("t", {"E01": ex.read_enquiry("E01")}, fake_ollama(*args, **kwargs), Path(folder))
            path = Path(folder, "t", "E01.json")
            return failures, json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def test_request_and_result(self):
        seen = []
        failures, record = self.run_case(reply_for("E01"), seen=seen)
        self.assertEqual((failures, len(seen)), (0, 1))
        self.assertEqual(seen[0]["format"], ex.SCHEMA)
        self.assertEqual(record["usage"], {"model": ex.MODEL, "version": "0123456789ab", "input_tokens": 2000,
                                           "output_tokens": 1000, "seconds": 2.5})

    def test_answer_sheet_is_never_sent(self):
        text = json.dumps(ex.request_for(ex.read_enquiry("E02")), ensure_ascii=False)
        self.assertNotIn(ANSWERS["E02"]["notes"], text)

    def test_unusable_replies_are_failures(self):
        for reply, reason, tokens in ((reply_for("E01"), "length", 2000), ("{cut", "stop", 2000),
                                      (reply_for("E01"), "stop", 7500)):
            self.assertEqual(self.run_case(reply, reason, tokens=tokens), (1, None))

    def test_missing_model(self):
        with self.assertRaises(ex.ModelError):
            ex.model_version(lambda path: {"models": []})

    def test_ollama_not_running(self):
        with mock.patch.object(ex, "OLLAMA", "http://127.0.0.1:9"), self.assertRaises(ex.ModelError):
            ex.call_ollama("/api/tags")

    def test_only_this_computer(self):
        self.assertTrue(ex.OLLAMA.startswith("http://127.0.0.1:"))


if __name__ == "__main__":
    unittest.main()
