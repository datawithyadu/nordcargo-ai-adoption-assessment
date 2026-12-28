"""Tests for extract.py. No API calls: a fake transport answers the SDK's requests.

Run: python -m unittest discover tests
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import anthropic
import httpx2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import evaluate as ev
import extract as ex

ANSWERS = ev.load_answers()


def reply_for(case):
    """The reply of a perfect AI: every stated value, quoted with the first line of the email."""
    quote = next(x for x in ex.read_enquiry(case).splitlines() if x.strip())
    facts = []
    for field in ex.STATED:
        value = ANSWERS[case]["expected"][field]
        if value is not None:
            text = {True: "yes", False: "no"}[value] if isinstance(value, bool) else str(value)
            facts.append({"field": field, "quote": quote, "value": text})
    return {"facts": facts, "urgent": False, "urgency_reason": "", "referenced_enquiries": []}


def fake_client(reply, stop_reason="end_turn", seen=None):
    def answer(request):
        if seen is not None:
            seen.append(json.loads(request.content))
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return httpx2.Response(200, json={
            "id": "msg_test", "type": "message", "role": "assistant", "model": ex.MODEL,
            "content": [{"type": "thinking", "thinking": "", "signature": "x"}, {"type": "text", "text": text}],
            "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": 2000, "output_tokens": 1000}})
    return anthropic.Anthropic(api_key="test", http_client=anthropic.DefaultHttpxClient(
        transport=httpx2.MockTransport(answer)))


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
    def run_case(self, *args, max_usd=1.0, **kwargs):
        with tempfile.TemporaryDirectory() as folder, mock.patch("builtins.print"):
            enquiries = {"E01": ex.read_enquiry("E01")}
            spent, failures = ex.run(fake_client(*args, **kwargs), "t", enquiries, max_usd, Path(folder))
            path = Path(folder, "t", "E01.json")
            return spent, failures, json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def test_request_and_result(self):
        seen = []
        spent, failures, record = self.run_case(reply_for("E01"), seen=seen)
        self.assertEqual((failures, len(seen)), (0, 1))
        self.assertEqual(seen[0]["model"], "claude-haiku-5-5")
        self.assertEqual(seen[0]["output_config"]["format"]["type"], "json_schema")
        self.assertAlmostEqual(spent, 0.0007)
        self.assertEqual(record["usage"]["cost_usd"], 0.0007)

    def test_answer_sheet_is_never_sent(self):
        text = json.dumps(ex.request_for(ex.read_enquiry("E02")), ensure_ascii=False)
        self.assertNotIn(ANSWERS["E02"]["notes"], text)

    def test_unusable_replies_are_failures(self):
        for reply, stop in ((reply_for("E01"), "max_tokens"), ("", "refusal"), ("{cut", "end_turn")):
            _, failures, record = self.run_case(reply, stop)
            self.assertEqual((failures, record), (1, None))

    def test_limit_stops_before_the_call(self):
        seen = []
        self.run_case(reply_for("E01"), seen=seen, max_usd=0.0001)
        self.assertEqual(seen, [])

    def test_no_client_without_run_option(self):
        with mock.patch.object(sys, "argv", ["extract.py", "unit-test"]), mock.patch("builtins.print"), \
                mock.patch.object(ex.anthropic, "Anthropic") as made:
            self.assertEqual(ex.main(), 0)
        made.assert_not_called()

    def test_env_file(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict("os.environ", clear=True):
            path = Path(folder, ".env")
            path.write_text('OTHER=1\nANTHROPIC_API_KEY="abc"\n', encoding="utf-8")
            ex.load_env(path)
            self.assertEqual(ex.os.environ["ANTHROPIC_API_KEY"], "abc")
            self.assertNotIn("OTHER", ex.os.environ)


if __name__ == "__main__":
    unittest.main()
