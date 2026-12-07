from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import IncomingEmployee


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return [
            {k: (v or "").strip() for k, v in row.items()}
            for row in csv.DictReader(handle)
            if any((v or "").strip() for v in row.values())
        ]


def parse_date(value: str) -> Optional[datetime]:
    value = (value or "").strip()
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d")


def _truthy(value: str) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "y"}


def _systems(value: str) -> tuple[str, ...]:
    parts = [p.strip() for p in (value or "").replace(";", "|").split("|") if p.strip()]
    return tuple(parts)


def load_roster(path: Path) -> list[IncomingEmployee]:
    people = []
    for row in _rows(path):
        start = parse_date(row.get("start_date", ""))
        people.append(
            IncomingEmployee(
                employee_id=row["employee_id"],
                full_name=row["full_name"],
                email=row["email"].lower(),
                target_title=row["target_title"],
                target_department=row.get("target_department", ""),
                employment_type=row.get("employment_type", "full_time"),
                location=row.get("location", ""),
                work_state=row.get("work_state", ""),
                country=row.get("country", "United States"),
                target_manager=row.get("target_manager", ""),
                acquirer_manager=row.get("acquirer_manager", ""),
                work_auth_status=row.get("work_auth_status", "unknown"),
                visa_type=row.get("visa_type", ""),
                current_systems=_systems(row.get("current_systems", "")),
                medical_plan=row.get("medical_plan", ""),
                dental_plan=row.get("dental_plan", ""),
                vision_plan=row.get("vision_plan", ""),
                pto_plan=row.get("pto_plan", ""),
                k401_match=row.get("k401_match", ""),
                equity_outstanding=_truthy(row.get("equity_outstanding", "")),
                offer_status=(row.get("offer_status") or "pending").lower(),
                laptop_assigned=_truthy(row.get("laptop_assigned", "")),
                start_date=start.date() if start else None,
                notes=row.get("notes", ""),
            )
        )
    return people


def load_title_catalog(path: Path) -> list[dict[str, str]]:
    return _rows(path)


def load_crosswalk(path: Path) -> list[dict[str, str]]:
    return _rows(path)


def load_benefits(path: Path) -> list[dict[str, str]]:
    return _rows(path)


def load_system_catalog(path: Path) -> list[dict[str, str]]:
    return _rows(path)


def load_provisioning(path: Path) -> dict[str, set[str]]:
    """employee_id -> set of already provisioned acquirer systems."""
    out: dict[str, set[str]] = {}
    for row in _rows(path):
        if (row.get("status") or "provisioned").lower() not in {"provisioned", "active", "done", "yes"}:
            continue
        out.setdefault(row["employee_id"], set()).add(row["system"])
    return out


def load_registered_states(path: Path) -> set[str]:
    return {row["state"].upper() for row in _rows(path) if row.get("state")}
