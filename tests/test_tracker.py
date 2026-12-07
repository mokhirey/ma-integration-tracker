from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from ma_tracker.cli import load_system_map
from ma_tracker.engine import map_title, run
from ma_tracker.loaders import (
    load_benefits,
    load_crosswalk,
    load_provisioning,
    load_registered_states,
    load_roster,
    load_system_catalog,
    load_title_catalog,
)
from ma_tracker.report import write_outputs

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
AS_OF = date(2026, 1, 20)
CLOSE = date(2026, 2, 2)


def _run():
    roster = load_roster(DATA / "fake_target_roster.csv")
    catalog = load_title_catalog(DATA / "fake_acquirer_titles.csv")
    crosswalk = load_crosswalk(DATA / "fake_title_crosswalk.csv")
    benefits = load_benefits(DATA / "fake_acquirer_benefits.csv")
    systems = load_system_catalog(DATA / "fake_acquirer_systems.csv")
    provisioning = load_provisioning(DATA / "fake_provisioning_status.csv")
    states = load_registered_states(DATA / "fake_acquirer_entities.csv")
    system_map = load_system_map(DATA / "fake_system_crosswalk.csv")
    plans, program_flags = run(
        roster, catalog, crosswalk, benefits, systems, provisioning, states, system_map, CLOSE
    )
    return {p.employee.employee_id: p for p in plans}, program_flags


class MappingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_title_catalog(DATA / "fake_acquirer_titles.csv")
        cls.crosswalk = load_crosswalk(DATA / "fake_title_crosswalk.csv")

    def test_crosswalk_senior_engineer(self):
        match = map_title("Sr. Software Engineer", self.catalog, self.crosswalk)
        self.assertEqual(match.method, "crosswalk")
        self.assertEqual(match.acquirer_level, "L5")
        self.assertEqual(match.confidence, "high")

    def test_unmapped_wizard_title(self):
        match = map_title("Forward Deployed Wizard", self.catalog, self.crosswalk)
        self.assertEqual(match.method, "unmapped")
        self.assertEqual(match.confidence, "none")


class DemoDealTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans, cls.program_flags = _run()

    def test_loads_twelve_people(self):
        self.assertEqual(len(self.plans), 12)

    def test_elena_is_ready(self):
        elena = self.plans["HAR-01"]
        self.assertEqual(elena.readiness_pct, 100)
        self.assertTrue(elena.ready)
        self.assertFalse(any(f.severity == "blocker" for f in elena.flags))
        self.assertEqual(elena.title.acquirer_level, "L4")

    def test_devon_title_is_a_blocker(self):
        devon = self.plans["HAR-04"]
        self.assertIn("title_unmapped", {f.code for f in devon.flags})
        self.assertFalse(devon.ready)
        self.assertFalse(devon.checks["title_mapped"])

    def test_sofia_florida_entity_flag(self):
        sofia = self.plans["HAR-07"]
        self.assertIn("entity_not_registered", {f.code for f in sofia.flags})
        self.assertFalse(sofia.checks["entity_supported"])

    def test_kenji_work_auth_and_laptop(self):
        kenji = self.plans["HAR-08"]
        codes = {f.code for f in kenji.flags}
        self.assertIn("work_auth_review", codes)
        self.assertIn("laptop_not_assigned", codes)
        self.assertFalse(kenji.checks["work_auth_clear"])

    def test_amira_missing_manager(self):
        amira = self.plans["HAR-09"]
        self.assertIn("missing_acquirer_manager", {f.code for f in amira.flags})

    def test_luis_contractor_conversion(self):
        luis = self.plans["HAR-10"]
        self.assertIn("contractor_conversion", {f.code for f in luis.flags})

    def test_grace_equity_and_finance_systems(self):
        grace = self.plans["HAR-11"]
        codes = {f.code for f in grace.flags}
        self.assertIn("equity_conversion", codes)
        self.assertIn("QuickBooks", grace.missing_systems)
        self.assertIn("Causal", grace.missing_systems)

    def test_samir_offer_pending(self):
        samir = self.plans["HAR-12"]
        self.assertIn("offer_not_accepted", {f.code for f in samir.flags})
        self.assertFalse(samir.checks["offer_accepted"])

    def test_marcus_missing_github_and_equity(self):
        marcus = self.plans["HAR-02"]
        self.assertIn("GitHub", marcus.missing_systems)
        self.assertIn("Jira", marcus.missing_systems)
        self.assertIn("equity_conversion", {f.code for f in marcus.flags})

    def test_naomi_title_needs_review(self):
        naomi = self.plans["HAR-03"]
        self.assertEqual(naomi.title.confidence, "medium")
        self.assertIn("title_needs_review", {f.code for f in naomi.flags})

    def test_program_benefit_notes_include_pto_and_vision(self):
        codes = {f.code for f in self.program_flags}
        self.assertIn("benefit_pto", codes)
        self.assertIn("benefit_vision", codes)

    def test_system_migrations_recorded(self):
        elena = self.plans["HAR-01"]
        self.assertTrue(any("GitLab → GitHub" in m for m in elena.system_migrations))
        self.assertTrue(any("BambooHR → Rippling" in m for m in elena.system_migrations))

    def test_report_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = write_outputs(
                list(self.plans.values()),
                self.program_flags,
                Path(tmp),
                AS_OF,
                CLOSE,
                "Cedar Robotics",
                "Harbor Analytics",
                "Project Willow",
            )
            report = (out / "day1_readiness_report.md").read_text(encoding="utf-8")
            self.assertIn("FICTIONAL DEAL DATA", report)
            self.assertIn("Elena Cho", report)
            self.assertIn("Forward Deployed Wizard", report)
            self.assertIn("entity_not_registered", report)
            self.assertTrue((out / "mapped_roster.csv").exists())
            self.assertTrue((out / "gap_flags.csv").exists())


if __name__ == "__main__":
    unittest.main()
