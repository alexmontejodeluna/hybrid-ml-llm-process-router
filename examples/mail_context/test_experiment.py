import json
from unittest import TestCase
from unittest.mock import patch

from experiment import (DIGEST, MODEL, OPTIONS, cases, classify, infer, payload,
                        score, summarize)


class ContextTests(TestCase):
    def setUp(self):
        self.rows = cases()
        self.predictions = {r["id"]: {"full": "finance_ap", "latest": "review"}
                            for r in self.rows}

    def test_design_balances_both_languages_and_scopes(self):
        self.assertEqual(len(self.rows), 120)
        for lang in ("es", "en"):
            for attach in (False, True):
                subset = [r for r in self.rows if r["lang"] == lang and r["attach"] == attach]
                self.assertEqual(len(subset), 30)
                for label in OPTIONS[:-1]:
                    self.assertEqual(sum(r["gold"] == label for r in subset), 6)

    def test_no_metadata_in_request(self):
        for r in self.rows:
            obj = json.loads(payload(r["latest"], r["previous"], r["attach"]))
            self.assertEqual(set(obj), {"latest", "previous"} if r["attach"] else {"latest"})
            self.assertEqual(obj["latest"], r["latest"])

    def test_unselected_history_does_not_change_payload(self):
        self.assertEqual(payload("a", "secret", False), payload("a", None, False))

    def test_missing_scope_or_required_text_stops_dispatch(self):
        for args in (("x", "y", None), ("x", "y", "false"), ("x", "", True), (" ", "x", True)):
            with self.assertRaises(ValueError):
                payload(*args)

    def test_observed_predictions_drive_selection(self):
        results = summarize(score(self.rows, self.predictions))
        self.assertEqual(results["selected"]["all"],
                         dict(correct=12, wrong=48, review=60, previous=60))
        self.assertEqual(results["full"]["all"]["previous"], 120)
        self.assertEqual(results["latest"]["all"]["previous"], 0)

    def test_malformed_predictions_are_never_counted(self):
        first = self.rows[0]["id"]
        self.predictions[first]["latest"] = "unknown"
        with self.assertRaises(ValueError):
            score(self.rows, self.predictions)
        del self.predictions[first]
        with self.assertRaises(ValueError):
            score(self.rows, self.predictions)

    @patch("experiment.api")
    def test_incomplete_or_unexpected_model_response_is_invalid(self, fake):
        valid = dict(model=MODEL, done=True, eval_count=1, message={"content": '{"team":"review"}'})
        for change in ({"done": False}, {"eval_count": 0}, {"model": "other"},
                       {"message": {"content": '{"team":"review","text":"extra"}'}}):
            fake.return_value = {**valid, **change}
            with self.assertRaises(ValueError):
                classify("x")

    @patch("experiment.api")
    def test_mismatched_model_stops_before_classifying(self, fake):
        fake.return_value = {"models": [{"name": MODEL, "digest": "not-" + DIGEST}]}
        with self.assertRaises(ValueError):
            infer(self.rows)
        self.assertEqual(fake.call_count, 1)

    def test_scored_rows_do_not_copy_email_bodies(self):
        for r in score(self.rows, self.predictions):
            self.assertEqual(set(r), {"id", "lang", "attach", "gold", "latest", "full", "selected"})
            self.assertIn(r["latest"], OPTIONS)

    @patch("experiment.api")
    def test_the_dispatched_message_excludes_unselected_history(self, fake):
        fake.return_value = dict(model=MODEL, done=True, eval_count=1,
                                 message={"content": '{"team":"it_ops"}'})
        request = payload("Fix the portal.", "EXCLUDED_MARKER", False)
        self.assertEqual(classify(request), "it_ops")
        body = fake.call_args.args[2]
        self.assertEqual(json.loads(body["messages"][1]["content"]),
                         {"latest": "Fix the portal."})
        self.assertNotIn("EXCLUDED_MARKER", json.dumps(body))
