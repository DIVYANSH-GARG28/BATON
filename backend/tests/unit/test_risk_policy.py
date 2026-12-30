import uuid

from app.models.custody import Battery, CustodyRecord
from app.models.enums import BatteryLifecycleStatus, HolderType, RiskLevel
from app.models.handover import BatteryConditionReport
from app.services.risk_service import evaluate_handover_risk


def _make_battery(status: BatteryLifecycleStatus = BatteryLifecycleStatus.ACTIVE) -> Battery:
    return Battery(
        id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        serial_number="SN-1",
        qr_code="QR-1",
        battery_type="LFP_48V",
        lifecycle_status=status,
    )


def _make_custody(org_id: uuid.UUID, holder_type: HolderType = HolderType.STATION) -> CustodyRecord:
    return CustodyRecord(
        id=uuid.uuid4(),
        battery_id=uuid.uuid4(),
        holder_type=holder_type,
        accountable_org_id=org_id,
    )


def test_risk_cross_org_alone_is_high():
    org_a, org_b = uuid.uuid4(), uuid.uuid4()
    res = evaluate_handover_risk(_make_battery(), _make_custody(org_a), HolderType.STATION, org_b, [])
    assert res.score == 50
    assert res.level == RiskLevel.HIGH


def test_risk_non_critical_damage_alone_is_medium():
    org_a = uuid.uuid4()
    rep = BatteryConditionReport(handover_id=uuid.uuid4(), reported_by=uuid.uuid4(), condition_grade="FAIR", damage_noted=True)
    res = evaluate_handover_risk(_make_battery(), _make_custody(org_a), HolderType.STATION, org_a, [rep])
    assert res.score == 35
    assert res.level == RiskLevel.MEDIUM


def test_risk_cross_org_plus_non_critical_damage_is_high_not_critical():
    org_a, org_b = uuid.uuid4(), uuid.uuid4()
    rep = BatteryConditionReport(handover_id=uuid.uuid4(), reported_by=uuid.uuid4(), condition_grade="FAIR", damage_noted=True)
    res = evaluate_handover_risk(_make_battery(), _make_custody(org_a), HolderType.STATION, org_b, [rep])
    assert res.score == 85
    assert res.level == RiskLevel.HIGH


def test_risk_person_to_person_plus_cross_org_is_high():
    org_a, org_b = uuid.uuid4(), uuid.uuid4()
    res = evaluate_handover_risk(_make_battery(), _make_custody(org_a, HolderType.PERSON), HolderType.PERSON, org_b, [])
    assert res.score == 75
    assert res.level == RiskLevel.HIGH


def test_risk_inactive_battery_is_critical():
    org_a = uuid.uuid4()
    res = evaluate_handover_risk(_make_battery(BatteryLifecycleStatus.QUARANTINED), _make_custody(org_a), HolderType.STATION, org_a, [])
    assert res.level == RiskLevel.CRITICAL


def test_risk_damaged_condition_is_critical():
    org_a = uuid.uuid4()
    rep = BatteryConditionReport(handover_id=uuid.uuid4(), reported_by=uuid.uuid4(), condition_grade="DAMAGED", damage_noted=True)
    res = evaluate_handover_risk(_make_battery(), _make_custody(org_a), HolderType.STATION, org_a, [rep])
    assert res.level == RiskLevel.CRITICAL
