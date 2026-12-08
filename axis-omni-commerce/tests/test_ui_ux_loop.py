import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agents.registry import AgentRegistry
from ui_ux_loop import CRITERIA, run_loop

def review(status="pass"):
    return {k: {"status": status, "evidence": "test fixture"} for k in CRITERIA}

class UIUXLoopTests(unittest.TestCase):
    def test_agent_registered(self):
        registry = AgentRegistry(Path(__file__).resolve().parents[1])
        self.assertIn("A14", registry.ids())
        self.assertIn("UI/UX Architect", registry.prompt("A14"))

    def test_complete_review_routes_and_passes(self):
        result = run_loop("test-pass", lambda *_: review())
        self.assertEqual(result["status_or_bottleneck"], "review_passed")
        self.assertEqual(len(result["receipts"]), 7)
        self.assertFalse(result["external_actions_performed"])

    def test_missing_evidence_blocks(self):
        data = review()
        data["photo_assets"]["evidence"] = ""
        result = run_loop("test-missing", lambda *_: data)
        self.assertEqual(result["status_or_bottleneck"], "blocked_missing_evidence")
        self.assertIn("photo_assets", result["dependencies"])

    def test_no_adapter_stops_at_revision(self):
        result = run_loop("test-revision", lambda *_: review("fail"))
        self.assertEqual(result["status_or_bottleneck"], "revision_required")

    def test_revision_receives_only_failed_criteria(self):
        data = review()
        data["photo_assets"]["status"] = "fail"
        calls = []
        result = run_loop("test-fix", lambda n, _: data if n == 1 else review(),
                          lambda failed: calls.append(failed) or True)
        self.assertEqual(calls, [("photo_assets",)])
        self.assertEqual(result["status_or_bottleneck"], "review_passed")

    def test_attempt_limit(self):
        result = run_loop("test-limit", lambda *_: review("fail"), lambda _: True)
        self.assertEqual(result["status_or_bottleneck"], "blocked_attempt_limit")
        self.assertEqual(len(result["evidence_or_output"]), 3)

    def test_angry_edition_first_review(self):
        import json
        root = Path(__file__).resolve().parents[1]
        evidence = json.loads((root / "data/ui_ux/angry_edition_initial_evidence.json").read_text())
        result = run_loop("AXIS Angry Edition", lambda *_: evidence)
        self.assertEqual(result["status_or_bottleneck"], "blocked_missing_evidence")
        self.assertIn("before_after_screenshots", result["evidence_or_output"][0]["failed"])
        print("A14 first project review:", json.dumps(result))
