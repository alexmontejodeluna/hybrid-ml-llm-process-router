from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from build import MODES, report, parse
from crm import Conflict, Inbox, Outdated, policy
from dialogs import dialogs
from run import HERE, payload, validate


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Inbox(Path(tmp.name)/"state.db")
        self.ids = ("Org", "T-1", 1)
        self.store.observe(*self.ids)

    def test_vote(self):
        self.assertEqual(policy("open","open"),"draft")
        self.assertEqual(policy("none","none"),"skip")
        self.assertEqual(policy("open","none"),"review")
        self.assertEqual(policy("none","open"),"review")
        with self.assertRaises(ValueError):
            policy("maybe","open")

    def test_no_decision_without_reviewable_item(self):
        with self.assertRaises(Conflict):
            self.store.human(*self.ids,approve=True)
        self.store.propose(*self.ids,"none","none")
        with self.assertRaises(Conflict):
            self.store.human(*self.ids,approve=True)

    def test_approval_is_local_and_idempotent(self):
        self.store.propose(*self.ids,"open","open")
        for _ in range(2):
            self.assertEqual(self.store.human(*self.ids,approve=True),"approved")
        self.assertEqual(self.store.propose(*self.ids,"open","open"),"approved")
        with self.assertRaises(Conflict):
            self.store.human(*self.ids,approve=False)

    def test_disagreement_requires_review(self):
        self.assertEqual(self.store.propose(*self.ids,"open","none"),"review")
        self.assertEqual(self.store.human(*self.ids,approve=False),"rejected")
        self.assertEqual(self.store.observe(*self.ids),"rejected")

    def test_explicit_cancellation(self):
        self.store.propose(*self.ids,"open","open")
        self.store.observe("Org","T-1",2,withdrawn=True)
        with self.assertRaises(Outdated):
            self.store.human(*self.ids,approve=True)
        with self.assertRaises(Outdated):
            self.store.propose("Org","T-1",2,"open","open")
        with self.assertRaises(Conflict):
            self.store.observe("Org","T-1",2)
        self.assertEqual(self.store.status("Org","T-1"),(2,"withdrawn"))

    def test_ordinary_new_message_invalidates(self):
        self.store.propose(*self.ids,"open","open")
        self.store.human(*self.ids,approve=True)
        self.assertEqual(self.store.observe("Org","T-1",2),"waiting")
        with self.assertRaises(Outdated):
            self.store.propose(*self.ids,"open","open")
        with self.assertRaises(Outdated):
            self.store.observe(*self.ids)

    def test_tenant_scope(self):
        self.assertIsNone(self.store.status("Other","T-1"))
        with self.assertRaises(Outdated):
            self.store.propose("Other","T-1",1,"open","open")

    def test_replay_conflict(self):
        self.store.propose(*self.ids,"open","open")
        with self.assertRaises(Conflict):
            self.store.propose(*self.ids,"none","none")

    def test_race(self):
        self.store.propose(*self.ids,"open","open")
        def attempt(approve):
            try:
                return self.store.human(*self.ids,approve=approve)
            except Conflict:
                return "blocked"
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(attempt,[True,False]))
        self.assertEqual(outcomes.count("blocked"),1)
        self.assertIn(self.store.status("Org","T-1")[1],outcomes)

    def test_input_types(self):
        with self.assertRaises(ValueError):
            self.store.observe("Org","T-1",True)
        with self.assertRaises(ValueError):
            self.store.observe(*self.ids,withdrawn="false")
        with self.assertRaises(ValueError):
            self.store.human(*self.ids,approve="false")


class Fixture(unittest.TestCase):
    def test_class_balance(self):
        rows = list(dialogs())
        self.assertEqual(Counter(r["label"] for r in rows),{"open":40,"none":60})
        self.assertEqual(Counter(r["lang"] for r in rows),{"es":50,"en":50})
        self.assertEqual(len({r["id"] for r in rows}),100)
        self.assertEqual(len({payload(r["turns"],m) for m in ("full","agent") for r in rows}),160)

    def test_pair_controls(self):
        rows = {r["id"]:r["turns"] for r in dialogs()}
        for name,accepted in rows.items():
            if name.endswith("-accepted"):
                stem = name.split("-")[0]+"-"
                cancelled = rows[stem+"cancelled"]
                self.assertEqual(accepted[0],cancelled[0])
                self.assertNotEqual(accepted[1],cancelled[1])
                self.assertEqual(payload(accepted,"agent"),payload(cancelled,"agent"))
                customer = rows[stem+"customer"]
                self.assertEqual([x["text"] for x in accepted],[x["text"] for x in customer])
                self.assertNotEqual(accepted[0]["speaker"],customer[0]["speaker"])

    def test_scope_and_no_label_leak(self):
        for r in dialogs():
            visible = json.loads(payload(r["turns"],"agent"))
            self.assertEqual(len(visible),1)
            self.assertEqual(set(visible[0]),{"text","speaker"})
            self.assertEqual(visible[0]["speaker"],"agent")
        with self.assertRaises(ValueError):
            payload([dict(speaker="customer",text="OK")],"agent")
        with self.assertRaises(ValueError):
            payload([dict(speaker="unknown",text="OK")],"full")


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE / "record.json").read_text(encoding="utf-8"))

    def test_parse(self):
        d = self.data
        lines = [f"ENGINE {d['ollama']} {d['digest']} {d['fingerprint']}",
                 f"CRM_SUMMARY calls {d['calls']}"]
        lines += [f"PRED {k} {v['full']} {v['agent']}" for k,v in d["predictions"].items()]
        self.assertEqual(parse(lines,d["source"]),d)
        for bad in (lines[:-1], lines+lines[-1:]):
            with self.assertRaises(ValueError):
                parse(bad,d["source"])

    def test_cache_integrity(self):
        data = deepcopy(self.data)
        p = data["predictions"]["01es-cancelled"]
        p["agent"] = "none" if p["agent"]=="open" else "open"
        with self.assertRaises(ValueError):
            validate(list(dialogs()),data)

    def test_accounting(self):
        report_data, rows = report(self.data)
        self.assertEqual(len(rows),100)
        for lang,size in (("es",50),("en",50),("all",100)):
            for mode in MODES:
                m = report_data["metrics"][lang][mode]
                self.assertEqual(sum(m[k] for k in ("extra","missed","correct","review")),size)
                self.assertEqual(m["cancelled"],m["drafts_by_case"]["cancelled"])
                if mode=="agent":
                    self.assertEqual(m["solved_cancel_pairs"],0)
                    self.assertGreaterEqual(m["missed"]+m["extra"],size//5)
