from pathlib import Path
import sys
import tempfile
import unittest
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agents.registry import AgentRegistry
from database.models import AxisOmniDB
from orchestrator.engine import AxisOmniEngine
from orchestrator.learning import CycleReport, improve
from orchestrator.state import RunStatus


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = AxisOmniDB(Path(self.tmp.name) / "test.db")
        self.addCleanup(self.db.conn.close)
        self.registry = AgentRegistry(ROOT)
        self.engine = AxisOmniEngine(self.registry, self.db)

    def test_all_declared_agents_inherit_protocol(self):
        config = json.loads((ROOT / "config/agent-registry-v3.json").read_text())
        self.assertEqual(len(self.registry.ids()), len(config["primary_roles"])+len(config["specialists"])+len(config["operating_personas"]))
        for agent in self.registry.ids():
            self.assertIn("Shared Resources and Durable Progressive Learning", self.registry.prompt(agent))
        self.assertTrue(self.registry.get("P2").can_veto)

    def test_resource_handoff_then_verified_learning_for_every_agent(self):
        for agent in self.registry.ids():
            state = self.engine.start("prove result")
            def execute(who, objective, prior, resources):
                self.assertEqual(who, agent)
                if prior is None:
                    return CycleReport("check", "waiting", "0", "need data", .2, (), "retry", ("source",))
                self.assertEqual(resources, ("authorized:source",))
                return CycleReport("use data", "verified candidate", "1", "rule proposal", .8, ("receipt:1",), "")
            improve(self.engine, state, agent, execute, lambda report: True, lambda req: ("authorized:source",))
            self.assertEqual(state.status, RunStatus.COMPLETED)
            self.assertEqual(state.current_role, "AXIS_OMNI")
            reports = self.db.conn.execute("SELECT count(*) FROM audit_events WHERE run_id=? AND event_type='cycle_report'", (state.run_id,)).fetchone()[0]
            self.assertEqual(reports, 2)

    def test_never_complete_without_evidence_or_verity(self):
        for evidence, verify in [((), True), (("ref",), False)]:
            state = self.engine.start("prove")
            improve(self.engine, state, "A15", lambda *a: CycleReport("try", "candidate", "unknown", "learn", .5, evidence, ""), lambda r: verify, lambda r: (), max_cycles=2)
            self.assertEqual(state.status, RunStatus.BLOCKED)
            with self.assertRaises(ValueError):
                self.engine.complete(state)

    def test_unavailable_resources_escalate(self):
        state = self.engine.start("prove")
        improve(self.engine, state, "A17", lambda *a: CycleReport("try", "blocked", "unknown", "learn", .5, (), "retry", ("CRM",)), lambda r: True, lambda r: ())
        self.assertEqual(state.status, RunStatus.BLOCKED)
        self.assertEqual(state.current_role, "AXIS_OMNI")
