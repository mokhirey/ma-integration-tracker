from __future__ import annotations

import csv
from collections import Counter
from datetime import date
from pathlib import Path

from .models import Flag, PersonPlan

BANNER = (
    "FICTIONAL DEAL DATA. 'Cedar Robotics' acquiring 'Harbor Analytics' (Project Willow) is made up "
    "for this demo. Not a real company, employee, or transaction."
)


def render_report(
    plans: list[PersonPlan],
    program_flags: list[Flag],
    as_of: date,
    close_date: date,
    acquirer: str,
    target: str,
    deal: str,
) -> str:
    ready = [p for p in plans if p.ready]
    blockers = sum(1 for p in plans if any(f.severity == "blocker" for f in p.flags))
    avg = round(sum(p.readiness_pct for p in plans) / len(plans)) if plans else 0
    unmapped = [p for p in plans if p.title.method == "unmapped"]
    entity = [p for p in plans if any(f.code == "entity_not_registered" for f in p.flags)]
    auth = [p for p in plans if any(f.code == "work_auth_review" for f in p.flags)]

    lines = [
        f"# Day-1 readiness report — {deal}",
        "",
        f"_{BANNER}_",
        "",
        f"{acquirer} acquiring {target}. Close / Day-1 target: {close_date.isoformat()}. Report as of {as_of.isoformat()}.",
        "",
        "## Summary",
        "",
        f"- Incoming employees on the roster: {len(plans)}",
        f"- Ready for Day 1 (every check passed, no blockers): {len(ready)}",
        f"- People with at least one blocker: {blockers}",
        f"- Average readiness score: {avg}%",
        f"- Titles still unmapped: {len(unmapped)}",
        f"- Work locations where the acquirer is not registered: {len(entity)}",
        f"- Work-authorization reviews still open: {len(auth)}",
        "",
        "The score is the share of these checks that already pass: title mapped, offer accepted, "
        "acquirer manager assigned, work authorization clear, work state is a registered entity, "
        "required systems provisioned, and a laptop assigned. It is a demo score, not a legal or finance sign-off.",
        "",
        "## Title mapping",
        "",
        "| Employee | Target title | Acquirer title | Level | Method | Confidence | Notes |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for plan in plans:
        t = plan.title
        title = f"{t.acquirer_title} {t.acquirer_level}".strip() or "— unmapped —"
        lines.append(
            f"| {plan.employee.full_name} | {plan.employee.target_title} | {title} | "
            f"{t.acquirer_level or '—'} | {t.method} | {t.confidence} | {t.notes or '—'} |"
        )

    lines += ["", "## Benefits — program-level differences", ""]
    if not program_flags:
        lines.append("_No benefit integration notes were listed in the acquirer catalog._")
    else:
        for flag in program_flags:
            lines.append(f"- **{flag.severity}** `{flag.code}`: {flag.message}")

    # Migrations rollup
    migrations: Counter[str] = Counter()
    for plan in plans:
        for item in plan.system_migrations:
            migrations[item] += 1
    lines += ["", "## Systems to migrate", ""]
    if not migrations:
        lines.append("_No system migrations recorded._")
    else:
        for item, count in migrations.most_common():
            lines.append(f"- {item} ({count} person/people)")

    lines += [
        "",
        "## Per-person readiness",
        "",
        "| ID | Name | Score | Ready | Blockers | Missing systems |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for plan in sorted(plans, key=lambda p: (p.readiness_pct, p.employee.full_name)):
        blockers_txt = "; ".join(f.code for f in plan.flags if f.severity == "blocker") or "—"
        missing = ", ".join(plan.missing_systems) or "—"
        lines.append(
            f"| {plan.employee.employee_id} | {plan.employee.full_name} | {plan.readiness_pct}% | "
            f"{'yes' if plan.ready else 'no'} | {blockers_txt} | {missing} |"
        )

    lines += ["", "## Open flags", ""]
    all_flags: list[tuple[PersonPlan, Flag]] = []
    for plan in plans:
        for flag in plan.flags:
            all_flags.append((plan, flag))
    order = {"blocker": 0, "warning": 1, "info": 2}
    all_flags.sort(key=lambda pair: (order.get(pair[1].severity, 9), pair[0].employee.full_name, pair[1].code))
    for plan, flag in all_flags:
        if flag.severity == "info" and flag.code in {"system_not_provisioned"}:
            continue  # already in the table; keep the report readable
        lines.append(f"- **{flag.severity}** `{flag.code}` — {plan.employee.full_name}: {flag.message}")

    lines += [
        "",
        "## Suggested work before Day 1",
        "",
        "1. Close every `title_unmapped` and `title_needs_review` row with People and the person's manager.",
        "2. Register or decide on people sitting in states where the acquirer has no payroll entity.",
        "3. Finish work-authorization reviews with Legal / People before any start-date confirmation.",
        "4. Provision missing required systems only for people whose offers are accepted.",
        "5. Brief incoming employees on PTO and benefits differences (especially unlimited → accrued, and vision elections).",
        "6. Put an equity conversion or cash-out memo in front of Legal / Finance for anyone with outstanding target equity.",
        "",
    ]
    return "\n".join(lines)


def write_outputs(
    plans: list[PersonPlan],
    program_flags: list[Flag],
    output: Path,
    as_of: date,
    close_date: date,
    acquirer: str,
    target: str,
    deal: str,
) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    (output / "day1_readiness_report.md").write_text(
        render_report(plans, program_flags, as_of, close_date, acquirer, target, deal),
        encoding="utf-8",
    )
    with (output / "mapped_roster.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "employee_id", "full_name", "email", "target_title", "acquirer_title",
                "acquirer_level", "mapping_method", "mapping_confidence", "offer_status",
                "acquirer_manager", "work_state", "work_auth_status", "readiness_pct",
                "ready", "missing_systems", "blocker_codes",
            ],
        )
        writer.writeheader()
        for plan in plans:
            writer.writerow(
                {
                    "employee_id": plan.employee.employee_id,
                    "full_name": plan.employee.full_name,
                    "email": plan.employee.email,
                    "target_title": plan.employee.target_title,
                    "acquirer_title": plan.title.acquirer_title,
                    "acquirer_level": plan.title.acquirer_level,
                    "mapping_method": plan.title.method,
                    "mapping_confidence": plan.title.confidence,
                    "offer_status": plan.employee.offer_status,
                    "acquirer_manager": plan.employee.acquirer_manager,
                    "work_state": plan.employee.work_state,
                    "work_auth_status": plan.employee.work_auth_status,
                    "readiness_pct": plan.readiness_pct,
                    "ready": "yes" if plan.ready else "no",
                    "missing_systems": "|".join(plan.missing_systems),
                    "blocker_codes": "|".join(f.code for f in plan.flags if f.severity == "blocker"),
                }
            )
    with (output / "gap_flags.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["employee_id", "name", "severity", "code", "message"],
        )
        writer.writeheader()
        for plan in plans:
            for flag in plan.flags:
                writer.writerow(
                    {
                        "employee_id": plan.employee.employee_id,
                        "name": plan.employee.full_name,
                        "severity": flag.severity,
                        "code": flag.code,
                        "message": flag.message,
                    }
                )
        for flag in program_flags:
            writer.writerow(
                {
                    "employee_id": "PROGRAM",
                    "name": deal,
                    "severity": flag.severity,
                    "code": flag.code,
                    "message": flag.message,
                }
            )
    (output / "README.txt").write_text(BANNER + "\n\nOpen day1_readiness_report.md first.\n", encoding="utf-8")
    return output
