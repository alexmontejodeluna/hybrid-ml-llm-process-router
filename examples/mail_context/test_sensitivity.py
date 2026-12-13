from unittest import TestCase

from experiment import cases, score, summarize
from sensitivity import contrast, sensitivity


class SensitivityTests(TestCase):
    def setUp(self):
        requests = cases()
        answers = {r["id"]: {"full": r["gold"], "latest": "review" if r["attach"] else r["gold"]}
                   for r in requests}
        self.rows = score(requests, answers)

    def test_exact_endpoints(self):
        for p, policy in [(0, "selected"), (1, "latest")]:
            self.assertEqual(sensitivity(self.rows, p), summarize(self.rows)[policy]["all"])

    def test_ten_percent_omitted_expectation(self):
        self.assertEqual(sensitivity(self.rows, .1),
                         {"correct": 114, "wrong": 0, "review": 6, "previous": 54})
        self.assertEqual(len(contrast(self.rows, True)["helped"]), 60)
        self.assertEqual(len(contrast(self.rows, False)["changed"]), 0)

    def test_invalid_rate_fails(self):
        for invalid in (-.05, 2, float("nan")):
            with self.assertRaises(ValueError):
                sensitivity(self.rows, invalid)

    def test_sufficiency_depends_on_messages_not_team_metadata(self):
        item = {"id": "test", "attach": False, "latest": "finance_ap",
                "full": "review", "gold": "finance_ap"}
        self.assertEqual(contrast([item], False)["hurt"], ["test"])
        self.assertEqual(sensitivity([item], .1)["previous"], 0)
