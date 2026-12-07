from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass(frozen=True)
class IncomingEmployee:
    employee_id: str
    full_name: str
    email: str
    target_title: str
    target_department: str
    employment_type: str
    location: str
    work_state: str
    country: str
    target_manager: str
    acquirer_manager: str
    work_auth_status: str
    visa_type: str
    current_systems: tuple[str, ...]
    medical_plan: str
    dental_plan: str
    vision_plan: str
    pto_plan: str
    k401_match: str
    equity_outstanding: bool
    offer_status: str  # accepted | pending | declined
    laptop_assigned: bool
    start_date: Optional[date]
    notes: str = ""


@dataclass
class TitleMatch:
    acquirer_title: str
    acquirer_level: str
    acquirer_department: str
    method: str  # exact | crosswalk | fuzzy | unmapped
    confidence: str  # high | medium | low | none
    notes: str = ""


@dataclass
class Flag:
    severity: str  # blocker | warning | info
    code: str
    message: str


@dataclass
class PersonPlan:
    employee: IncomingEmployee
    title: TitleMatch
    flags: list[Flag] = field(default_factory=list)
    required_systems: list[str] = field(default_factory=list)
    provisioned_systems: list[str] = field(default_factory=list)
    missing_systems: list[str] = field(default_factory=list)
    system_migrations: list[str] = field(default_factory=list)
    checks: dict[str, bool] = field(default_factory=dict)

    @property
    def readiness_pct(self) -> int:
        if not self.checks:
            return 0
        return round(100 * sum(1 for v in self.checks.values() if v) / len(self.checks))

    @property
    def ready(self) -> bool:
        return self.readiness_pct == 100 and not any(f.severity == "blocker" for f in self.flags)
