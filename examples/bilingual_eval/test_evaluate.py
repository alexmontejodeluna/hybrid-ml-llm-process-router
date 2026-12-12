import unittest
from unittest.mock import patch
import evaluate as e


class EvaluationTests(unittest.TestCase):
    def test_pairs(self):
        cases = e.load_cases()
        self.assertEqual(len({case[lang] for case in cases for lang in ("es","en")}), 60)

    def test_gate_includes_exact_threshold(self):
        rows = [dict(lang=lang, gold="hr_people", ml="finance_ap", qwen="hr_people", score=score)
                for lang in ("en", "es") for score in (0.7999, 0.8)]
        for row in e.summary(rows).values():
            self.assertEqual(row["fallback_calls"], 1)
            self.assertEqual(row["hybrid_correct"], 1)
            self.assertEqual(row["ml_auto_wrong"], 1)
            self.assertEqual(row["qwen_correct"], 2)

    def test_no_fake_predictions_in_baseline(self):
        for row in e.summary(e.measure()).values():
            self.assertNotIn("qwen_correct", row)
            self.assertNotIn("hybrid_correct", row)
            self.assertEqual(row["fallback_calls"] + row["ml_auto"], 30)

    @patch("evaluate.api")
    def test_invalid_generation_fails(self, api):
        api.return_value = {"model": e.MODEL, "eval_count": 8, "done": True,
                            "message": {"content": '{"team":"other"}'}}
        with self.assertRaises(ValueError):
            e.classify("test")

    def test_reject_incomplete_replay(self):
        with self.assertRaises(ValueError):
            e.measure(replay={})


if __name__ == "__main__":
    unittest.main()
