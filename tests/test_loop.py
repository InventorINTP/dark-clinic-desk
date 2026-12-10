"""Regression tests for contracts, rework loop and stop rules (local/mock mode).
Run:  python -m unittest discover -s tests -v
These tests prove the RULES work. They do not prove anything about BAND.
"""
import argparse
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import orchestrator as orch  # noqa: E402

INPUTS = ROOT / "examples" / "week_001" / "inputs"


def run_local(fault, max_rounds=3):
    a = argparse.Namespace(inputs=str(INPUTS), run_id="t", force=True, max_rounds=max_rounds, fault=fault,
                           agents_config=None, agent_timeout=30, total_timeout=60)
    try:
        orch.cmd_local(a)
        code = 0
    except SystemExit as e:
        code = e.code
    return orch.RUNS / "t", code


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._runs = orch.RUNS
        orch.RUNS = self.tmp

    def tearDown(self):
        orch.RUNS = self._runs
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_clean_run_passes_round_1(self):
        d, code = run_local("none")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads((d / "status.json").read_text())["round"], 1)

    def test_fault_is_caught_and_reworked_once(self):
        d, code = run_local("once")
        self.assertEqual(code, 0)
        st = json.loads((d / "status.json").read_text())
        self.assertEqual((st["status"], st["round"]), ("AWAITING_HUMAN_APPROVAL", 2))
        v1 = json.loads((d / "verdicts" / "round_1.json").read_text())
        ids = {c["check_id"] for r in v1["results"] for c in r["failed_checks"]}
        self.assertTrue({"BANNED_PHRASE", "S_LEAVE"} <= ids)

    def test_stuck_worker_escalates_no_progress(self):
        d, code = run_local("always")
        self.assertEqual(code, 2)
        self.assertTrue(json.loads((d / "status.json").read_text())["reason"].startswith("NO_PROGRESS"))
        self.assertFalse((d / "round_3").exists())  # stopped before wasting more rounds

    def test_max_rounds_is_enforced(self):
        d, code = run_local("once", max_rounds=1)
        self.assertEqual(code, 2)
        self.assertTrue(json.loads((d / "status.json").read_text())["reason"].startswith(("REVIEWER_ESCALATED", "MAX_ROUNDS")))

    def test_reviewer_cannot_pass_failing_work(self):
        d, _ = run_local("once")
        shutil.rmtree(d / "round_2")
        (d / "verdicts" / "round_2.json").unlink()
        p = d / "verdicts" / "round_1.json"
        v = json.loads(p.read_text())
        v["overall"] = "PASS"
        p.write_text(json.dumps(v))
        state, reason, _ = orch.evaluate_run(d, 3)
        self.assertEqual(state, "ESCALATE")
        self.assertTrue(reason.startswith("REVIEWER_PASSED_FAILING_WORK"))

    def test_stale_review_is_rejected(self):
        d, _ = run_local("none")
        f = d / "round_1" / "worker_a.json"
        o = json.loads(f.read_text())
        o["outputs"][0]["text"] += " "
        f.write_text(json.dumps(o))
        state, reason, _ = orch.evaluate_run(d, 3)
        self.assertEqual(state, "ESCALATE")
        self.assertTrue(reason.startswith("STALE_REVIEW"))

    def test_extra_round_dir_is_rejected(self):
        d, _ = run_local("none")
        (d / "round_4").mkdir()
        self.assertEqual(orch.evaluate_run(d, 3)[0], "ESCALATE")


if __name__ == "__main__":
    unittest.main()
