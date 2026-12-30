from dataclasses import dataclass

from app.models.custody import Battery, CustodyRecord
from app.models.enums import BatteryLifecycleStatus, HolderType, RiskLevel
from app.models.handover import BatteryConditionReport

RISK_POLICY_VERSION = "1.0.0"


@dataclass(frozen=True)
class RiskEvaluation:
    score: int
    level: RiskLevel
    reasons: list[str]
    policy_version: str = RISK_POLICY_VERSION


def evaluate_handover_risk(
    battery: Battery,
    from_custody: CustodyRecord,
    proposed_holder_type: HolderType,
    proposed_accountable_org_id,
    condition_reports: list[BatteryConditionReport],
) -> RiskEvaluation:
    """Deterministic, backend-controlled risk classification.

    Precedence:
    1. Hard blockers (inactive battery, DAMAGED/CRITICAL condition) -> CRITICAL (blocked).
    2. Additive score >= 50 -> HIGH (photo + human approval).
    3. Additive score >= 20 -> MEDIUM (OTP or kiosk check).
    4. Additive score < 20 -> LOW (fast path).
    """
    score = 0
    reasons: list[str] = []
    hard_blocker = False

    if battery.lifecycle_status != BatteryLifecycleStatus.ACTIVE:
        score += 100
        hard_blocker = True
        reasons.append(f"Battery lifecycle is {battery.lifecycle_status.value}")

    for report in condition_reports:
        if report.condition_grade.upper() in {"DAMAGED", "CRITICAL"}:
            score += 80
            hard_blocker = True
            reasons.append(f"Critical/damaged condition reported: {report.condition_grade}")
            break
        if report.damage_noted:
            score += 35
            reasons.append("Non-critical damage noted")
            break

    if from_custody.accountable_org_id != proposed_accountable_org_id:
        score += 50
        reasons.append("Cross-organisation transfer")

    if (
        from_custody.holder_type == HolderType.PERSON
        and proposed_holder_type == HolderType.PERSON
    ):
        score += 25
        reasons.append("Person-to-person transfer")

    if hard_blocker:
        level = RiskLevel.CRITICAL
    elif score >= 50:
        level = RiskLevel.HIGH
    elif score >= 20:
        level = RiskLevel.MEDIUM
    else:
        level = RiskLevel.LOW

    return RiskEvaluation(score=score, level=level, reasons=reasons)
