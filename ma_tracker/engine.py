from __future__ import annotations

import re
from difflib import SequenceMatcher

from .models import Flag, IncomingEmployee, PersonPlan, TitleMatch


def normalize_title(value: str) -> str:
    text = (value or "").lower()
    text = text.replace("&", " and ")
    repl = {
        "sr.": "senior",
        "sr ": "senior ",
        "jr.": "junior",
        "jr ": "junior ",
        "full stack dev": "software engineer",
        "full-stack dev": "software engineer",
        "fullstack developer": "software engineer",
        "software developer": "software engineer",
        "people ops": "people operations",
        "people op ": "people operations ",
        "genl": "generalist",
    }
    for old, new in repl.items():
        text = text.replace(old, new)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def map_title(
    target_title: str,
    catalog: list[dict[str, str]],
    crosswalk: list[dict[str, str]],
    fuzzy_threshold: float = 0.86,
) -> TitleMatch:
    raw = (target_title or "").strip()
    if not raw:
        return TitleMatch("", "", "", "unmapped", "none", "No target title on the roster.")

    def _from_crosswalk(row: dict[str, str]) -> TitleMatch:
        return TitleMatch(
            acquirer_title=row.get("acquirer_title", ""),
            acquirer_level=row.get("acquirer_level", ""),
            acquirer_department=row.get("acquirer_department", ""),
            method="crosswalk",
            confidence=(row.get("confidence") or "high").lower(),
            notes=row.get("notes", ""),
        )

    for row in crosswalk:
        if row.get("target_title", "").strip().lower() == raw.lower():
            return _from_crosswalk(row)
    for row in crosswalk:
        if normalize_title(row.get("target_title", "")) == normalize_title(raw):
            return _from_crosswalk(row)

    norm = normalize_title(raw)
    exact = [
        row
        for row in catalog
        if normalize_title(row.get("title", "")) == norm
        or normalize_title(f"{row.get('title', '')} {row.get('level', '')}") == norm
    ]
    if len(exact) == 1:
        row = exact[0]
        return TitleMatch(row["title"], row.get("level", ""), row.get("department", ""), "exact", "high")
    if len(exact) > 1:
        levels = ", ".join(sorted({r.get("level", "") for r in exact}))
        return TitleMatch(
            exact[0]["title"],
            "",
            exact[0].get("department", ""),
            "exact",
            "medium",
            f"Title matches more than one level ({levels}); pick a level before offers go out.",
        )

    best = None
    best_score = 0.0
    for row in catalog:
        score = SequenceMatcher(None, norm, normalize_title(row.get("title", ""))).ratio()
        if score > best_score:
            best_score = score
            best = row
    if best is not None and best_score >= fuzzy_threshold:
        return TitleMatch(
            best["title"],
            best.get("level", ""),
            best.get("department", ""),
            "fuzzy",
            "medium",
            f"Fuzzy match at {best_score:.2f}. Confirm before using this in an offer or HRIS profile.",
        )
    return TitleMatch("", "", "", "unmapped", "none", f"No catalog or crosswalk match for '{raw}'.")


def required_systems_for(employee: IncomingEmployee, title: TitleMatch, catalog: list[dict[str, str]]) -> list[str]:
    dept = title.acquirer_department or employee.target_department
    required = []
    for row in catalog:
        applies = {p.strip() for p in (row.get("applies_to") or "all").split("|") if p.strip()}
        if "all" in {a.lower() for a in applies} or dept in applies:
            required.append(row["system"])
    # Preserve catalog order, unique
    seen = set()
    out = []
    for name in required:
        if name not in seen:
            seen.add(name)
            out.append(name)
    return out


def system_migrations(current: tuple[str, ...], mapping: dict[str, str]) -> list[str]:
    notes = []
    for system in current:
        key = system.strip()
        if not key:
            continue
        dest = mapping.get(key.lower()) or mapping.get(key)
        if dest and dest.lower() != key.lower():
            notes.append(f"{key} → {dest}")
        elif dest is None:
            # only mention if it looks like a tool we care about and isn't already an acquirer system
            notes.append(f"{key} has no documented acquirer equivalent")
    return notes


def program_benefit_gaps(acquirer_benefits: list[dict[str, str]]) -> list[Flag]:
    """Program-level benefit differences, from the acquirer catalog notes."""
    flags = []
    for row in acquirer_benefits:
        if row.get("integration_note"):
            flags.append(
                Flag(
                    severity=row.get("severity") or "info",
                    code=f"benefit_{row['benefit'].lower().replace(' ', '_')}",
                    message=row["integration_note"],
                )
            )
    return flags


def assess(
    employee: IncomingEmployee,
    title: TitleMatch,
    required_systems: list[str],
    provisioned: set[str],
    registered_states: set[str],
    system_map: dict[str, str],
    close_date,
) -> PersonPlan:
    flags: list[Flag] = []
    if title.method == "unmapped":
        flags.append(Flag("blocker", "title_unmapped", title.notes or f"{employee.full_name}'s title is unmapped."))
    elif title.confidence in {"medium", "low"} or "review" in title.notes.lower():
        flags.append(Flag("warning", "title_needs_review", title.notes or "Title mapping needs a human review."))

    if employee.offer_status == "declined":
        flags.append(Flag("blocker", "offer_declined", f"{employee.full_name} declined; remove from the Day-1 roster."))
    elif employee.offer_status != "accepted":
        flags.append(Flag("blocker", "offer_not_accepted", f"{employee.full_name}'s offer is {employee.offer_status}."))

    if not employee.acquirer_manager:
        flags.append(Flag("blocker", "missing_acquirer_manager", f"No acquirer-side manager listed for {employee.full_name}."))

    auth = employee.work_auth_status.lower()
    if auth in {"unknown", "visa_needs_review", "needs_review"}:
        flags.append(
            Flag(
                "blocker",
                "work_auth_review",
                f"Work authorization needs review for {employee.full_name}"
                + (f" ({employee.visa_type})." if employee.visa_type else "."),
            )
        )

    if employee.country.lower() in {"united states", "usa", "us"}:
        state = employee.work_state.upper()
        if state and state not in registered_states:
            flags.append(
                Flag(
                    "blocker",
                    "entity_not_registered",
                    f"{employee.full_name} works in {state}, where the acquirer is not yet registered for payroll / employment.",
                )
            )
        elif not state:
            flags.append(Flag("warning", "missing_work_state", f"No work state listed for {employee.full_name}."))

    if employee.employment_type.lower() in {"contractor", "contract"}:
        flags.append(
            Flag(
                "warning",
                "contractor_conversion",
                f"{employee.full_name} is a contractor at the target. Decide convert-to-FTE vs. keep contractor before Day 1.",
            )
        )

    if employee.equity_outstanding:
        flags.append(
            Flag(
                "warning",
                "equity_conversion",
                f"{employee.full_name} has outstanding target equity. Legal / Finance need a conversion or cash-out plan.",
            )
        )

    if not employee.laptop_assigned:
        flags.append(Flag("warning", "laptop_not_assigned", f"No acquirer laptop assigned yet for {employee.full_name}."))

    if not employee.vision_plan:
        flags.append(
            Flag(
                "info",
                "vision_election_needed",
                f"{employee.full_name} has no vision coverage on the target plan; include vision in the acquirer enrollment walkthrough.",
            )
        )
    if "unlimited" in (employee.pto_plan or "").lower():
        flags.append(
            Flag(
                "info",
                "pto_policy_change",
                f"{employee.full_name} is on unlimited PTO today; the acquirer uses accrued time off. This needs a clear, early explanation.",
            )
        )

    missing = [s for s in required_systems if s not in provisioned]
    for system in missing:
        flags.append(
            Flag(
                "warning" if employee.offer_status == "accepted" else "info",
                "system_not_provisioned",
                f"{system} is required and not yet provisioned for {employee.full_name}.",
            )
        )

    migrations = system_migrations(employee.current_systems, system_map)

    checks = {
        "title_mapped": title.method != "unmapped",
        "offer_accepted": employee.offer_status == "accepted",
        "manager_assigned": bool(employee.acquirer_manager),
        "work_auth_clear": auth in {"citizen", "permanent_resident", "green_card", "authorized"},
        "entity_supported": (employee.work_state.upper() in registered_states) if employee.work_state else False,
        "systems_provisioned": not missing,
        "laptop_assigned": employee.laptop_assigned,
    }

    return PersonPlan(
        employee=employee,
        title=title,
        flags=flags,
        required_systems=required_systems,
        provisioned_systems=[s for s in required_systems if s in provisioned],
        missing_systems=missing,
        system_migrations=migrations,
        checks=checks,
    )


def run(
    roster: list[IncomingEmployee],
    catalog: list[dict[str, str]],
    crosswalk: list[dict[str, str]],
    benefits: list[dict[str, str]],
    system_catalog: list[dict[str, str]],
    provisioning: dict[str, set[str]],
    registered_states: set[str],
    system_map: dict[str, str],
    close_date,
) -> tuple[list[PersonPlan], list[Flag]]:
    plans = []
    for employee in roster:
        title = map_title(employee.target_title, catalog, crosswalk)
        required = required_systems_for(employee, title, system_catalog)
        provisioned = provisioning.get(employee.employee_id, set())
        plans.append(
            assess(employee, title, required, provisioned, registered_states, system_map, close_date)
        )
    plans.sort(key=lambda p: (p.readiness_pct, p.employee.last_name_key if hasattr(p.employee, "last_name_key") else p.employee.full_name))
    plans.sort(key=lambda p: p.readiness_pct)
    return plans, program_benefit_gaps(benefits)
