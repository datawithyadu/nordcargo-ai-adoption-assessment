"""Tests for extract.py. No model is called and nothing is paid: stand-ins answer.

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


def fake_client(reply, stop_reason="end_turn", seen=None):
    def answer(request):
        if seen is not None:
            seen.append(json.loads(request.content))
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return httpx2.Response(200, json={
            "id": "msg_test", "type": "message", "role": "assistant", "model": ex.API_MODEL,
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
    def run_case(self, ask, max_usd=None):
        with tempfile.TemporaryDirectory() as folder, mock.patch("builtins.print"):
            spent, failures = ex.run("t", {"E01": ex.read_enquiry("E01")}, ask, max_usd, Path(folder))
            path = Path(folder, "t", "E01.json")
            return spent, failures, json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def local(self, *args, **kwargs):
        return self.run_case(lambda e: ex.ask_local(e, "0123456789ab", fake_ollama(*args, **kwargs)))

    def api(self, *args, max_usd=1.0, **kwargs):
        return self.run_case(lambda e: ex.ask_api(e, fake_client(*args, **kwargs)), max_usd)

    def test_local_request_and_result(self):
        seen = []
        _, failures, record = self.local(reply_for("E01"), seen=seen)
        self.assertEqual((failures, len(seen)), (0, 1))
        self.assertEqual(seen[0]["format"], ex.SCHEMA)
        self.assertEqual(record["usage"], {"model": ex.MODEL, "version": "0123456789ab", "input_tokens": 2000,
                                           "output_tokens": 1000, "seconds": 2.5, "cost_usd": 0})

    def test_api_request_and_result(self):
        seen = []
        spent, failures, record = self.api(reply_for("E01"), seen=seen)
        self.assertEqual((failures, len(seen)), (0, 1))
        self.assertEqual(seen[0]["model"], "claude-opus-5-6")
        self.assertEqual(seen[0]["output_config"]["format"], {"type": "json_schema", "schema": ex.SCHEMA})
        self.assertAlmostEqual(spent, 0.028)
        self.assertEqual(record["usage"]["cost_usd"], 0.028)

    def test_both_models_get_the_same_text(self):
        local, api = ex.request_for("text"), ex.api_request_for("text")
        self.assertEqual(local["messages"], [{"role": "system", "content": api["system"]}, *api["messages"]])

    def test_answer_sheet_is_never_sent(self):
        for request in (ex.request_for, ex.api_request_for):
            text = json.dumps(request(ex.read_enquiry("E02")), ensure_ascii=False)
            self.assertNotIn(ANSWERS["E02"]["notes"], text)

    def test_unusable_replies_are_failures(self):
        good = reply_for("E01")
        for reply, reason, tokens in ((good, "length", 2000), ("{cut", "stop", 2000), (good, "stop", 7500)):
            self.assertEqual(self.local(reply, reason, tokens=tokens)[1:], (1, None))
        for reply, reason in ((good, "max_tokens"), (good, "schema_enforcement_failed"), ("", "refusal"),
                              ("{cut", "end_turn")):
            self.assertEqual(self.api(reply, reason)[1:], (1, None))

    def test_limit_stops_before_the_call(self):
        seen = []
        self.assertEqual(self.api(reply_for("E01"), seen=seen, max_usd=0.01)[1:], (1, None))
        self.assertEqual(seen, [])

    def main(self, *argv):
        with mock.patch.object(sys, "argv", ["extract.py", *argv]), mock.patch("builtins.print"), \
                mock.patch("sys.stderr"):
            return ex.main()

    def test_nothing_is_paid_without_run_option(self):
        with mock.patch.object(ex.anthropic, "Anthropic") as made:
            self.assertEqual(self.main("unit-test", "--model", "api"), 0)
        made.assert_not_called()

    def test_no_key(self):
        for text, expected in (("Could not resolve authentication method. Expected one of", 2), ("other", None)):
            with mock.patch.object(ex.anthropic, "Anthropic") as made, mock.patch.object(ex, "load_env"):
                made.return_value.messages.create.side_effect = TypeError(text)
                if expected:
                    self.assertEqual(self.main("unit-test", "--model", "api", "--run"), expected)
                else:
                    self.assertRaises(TypeError, self.main, "unit-test", "--model", "api", "--run")

    def test_models_are_not_mixed_in_one_run(self):
        with mock.patch.object(ex, "models_used", return_value={ex.MODEL}), self.assertRaises(SystemExit):
            self.main("unit-test", "--model", "api")

    def test_env_file(self):
        key = "sk-ant-test_1-A"
        for line in (f'ANTHROPIC_API_KEY="{key}"', f"Nord-Cargo-test={key}", f"Nord-Cargo-test: {key}",
                     f"Nord-Cargo-test\n{key}", key):
            with tempfile.TemporaryDirectory() as folder, mock.patch.dict("os.environ", clear=True):
                path = Path(folder, ".env")
                path.write_text(f"OTHER=1\n{line}\n", encoding="utf-8")
                ex.load_env(path)
                self.assertEqual(ex.os.environ.get("ANTHROPIC_API_KEY"), key, line)
                self.assertNotIn("OTHER", ex.os.environ)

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
