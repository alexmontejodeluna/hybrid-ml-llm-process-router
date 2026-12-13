import json
from unittest import TestCase
from unittest.mock import Mock

from draft import Draft, propose
from experiment import cases, replay


class DraftTests(TestCase):
    def test_forward_without_history_never_calls_model(self):
        predict = Mock()
        for row in cases():
            if row["attach"]:
                result = propose("forward", row["latest"], row["previous"], False, predict)
                self.assertEqual(result, Draft("request_previous"))
        predict.assert_not_called()

    def test_ambiguous_scope_and_incomplete_context_require_attention(self):
        predict = Mock()
        for action, old, flag in [("new", "abc", True), ("forward", None, True),
                                  ("unknown", "abc", False), ("new", "", None)]:
            self.assertIsNone(propose(action, "request", old, flag, predict).team)
        predict.assert_not_called()

    def test_accepted_inputs_generate_drafts_only(self):
        for row, answers in zip(cases(), replay(), strict=True):
            action = "forward" if row["attach"] else "new"
            def predict(text):
                return answers["full" if "previous" in json.loads(text) else "latest"]
            draft = propose(action, row["latest"], row["previous"], row["attach"], predict)
            answer = answers["selected"]
            expected = Draft("review") if answer == "review" else Draft("suggestion", answer)
            self.assertEqual(draft, expected)

    def test_failure_or_abstention_does_not_assign_a_team(self):
        for predict in (Mock(side_effect=TimeoutError), Mock(return_value="review"),
                        Mock(return_value="unexpected")):
            self.assertEqual(propose("new", "x", None, False, predict), Draft("review"))
