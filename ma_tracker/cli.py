from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from .engine import run
from .loaders import (
    load_benefits,
    load_crosswalk,
    load_provisioning,
    load_registered_states,
    load_roster,
    load_system_catalog,
    load_title_catalog,
    _rows,
)
from .report import write_outputs

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
DATA = PACKAGE_ROOT / "data"
DEFAULT_OUTPUT = PACKAGE_ROOT / "output"

ACQUIRER = "Cedar Robotics"
TARGET = "Harbor Analytics"
DEAL = "Project Willow"


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def load_system_map(path: Path) -> dict[str, str]:
    mapping = {}
    for row in _rows(path):
        mapping[row["target_system"].lower()] = row["acquirer_system"]
    return mapping


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Map an acquired roster to the acquirer's titles, benefits, and systems, and write a Day-1 readiness report.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    run_p = sub.add_parser("run", help="Run against a folder of CSV exports.")
    run_p.add_argument("--data", type=Path, default=DATA)
    run_p.add_argument("--output", "-o", type=Path, default=DEFAULT_OUTPUT)
    run_p.add_argument("--as-of", type=_parse_date, default=None)
    run_p.add_argument("--close-date", type=_parse_date, default=None)
    sub.add_parser("demo", help="Run the bundled fictional deal (Project Willow).")
    return parser


def _execute(data: Path, output: Path, as_of: date, close_date: date) -> int:
    if not data.exists():
        print(f"Data folder not found: {data}", file=sys.stderr)
        return 1
    roster = load_roster(data / "fake_target_roster.csv")
    catalog = load_title_catalog(data / "fake_acquirer_titles.csv")
    crosswalk = load_crosswalk(data / "fake_title_crosswalk.csv")
    benefits = load_benefits(data / "fake_acquirer_benefits.csv")
    systems = load_system_catalog(data / "fake_acquirer_systems.csv")
    provisioning = load_provisioning(data / "fake_provisioning_status.csv")
    states = load_registered_states(data / "fake_acquirer_entities.csv")
    system_map = load_system_map(data / "fake_system_crosswalk.csv")
    plans, program_flags = run(
        roster, catalog, crosswalk, benefits, systems, provisioning, states, system_map, close_date
    )
    write_outputs(plans, program_flags, output, as_of, close_date, ACQUIRER, TARGET, DEAL)
    ready = sum(1 for p in plans if p.ready)
    blockers = sum(1 for p in plans if any(f.severity == "blocker" for f in p.flags))
    print(f"{DEAL}: {TARGET} → {ACQUIRER} (fictional). Close / Day-1 {close_date.isoformat()}, as of {as_of.isoformat()}.")
    print(f"Roster: {len(plans)}. Ready: {ready}. People with blockers: {blockers}.")
    for plan in sorted(plans, key=lambda p: p.readiness_pct):
        flags = ",".join(f.code for f in plan.flags if f.severity == "blocker") or "—"
        print(f"  - {plan.employee.employee_id} {plan.employee.full_name}: {plan.readiness_pct}%  blockers={flags}")
    print(f"Wrote {output / 'day1_readiness_report.md'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "demo":
        return _execute(DATA, DEFAULT_OUTPUT, date(2026, 1, 20), date(2026, 2, 2))
    as_of = args.as_of or date.today()
    close_date = args.close_date or date(2026, 2, 2)
    return _execute(args.data, args.output, as_of, close_date)


if __name__ == "__main__":
    raise SystemExit(main())
