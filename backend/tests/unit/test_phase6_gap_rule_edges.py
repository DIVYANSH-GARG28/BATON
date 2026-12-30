from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.custody import Battery, CustodyRecord
from app.models.enums import GapType, HandoverStatus, HolderType
from app.models.handover import BatteryConditionReport, Handover, HandoverAcknowledgment
from app.models.incidents import ReconciliationSession
from app.services.gap_rules import detect_gaps_for_org


class RuleSession:
    def __init__(self, handovers, reports=(), acknowledgments=()):
        self.rows = {
            Handover: handovers,
            BatteryConditionReport: reports,
            HandoverAcknowledgment: acknowledgments,
            ReconciliationSession: (),
        }

    def scalars(self, statement):
        entity = statement.column_descriptions[0]["entity"]
        return SimpleNamespace(all=lambda: self.rows[entity])


def handover(status, expires_at):
    return SimpleNamespace(
        id=uuid4(), battery_id=uuid4(), status=status, expires_at=expires_at,
        proposed_holder_type=HolderType.STATION, proposed_holder_user_id=None,
    )


@pytest.mark.parametrize("status", [
    HandoverStatus.ACCEPTED, HandoverStatus.CANCELLED, HandoverStatus.REFUSED,
])
def test_terminal_handovers_do_not_have_acknowledgment_gaps(status):
    h = handover(status, datetime.now(timezone.utc) - timedelta(minutes=1))
    gaps = detect_gaps_for_org(RuleSession([h]), uuid4())
    assert not any(g.gap_type == GapType.ACKNOWLEDGMENT_GAP for g in gaps)


def test_no_deadline_does_not_imply_expired_acknowledgment_window():
    h = handover(HandoverStatus.PENDING, None)
    gaps = detect_gaps_for_org(RuleSession([h]), uuid4())
    assert not any(g.gap_type == GapType.ACKNOWLEDGMENT_GAP for g in gaps)


def test_blocked_handover_without_unresolved_custody_does_not_imply_ack_gap():
    h = handover(HandoverStatus.BLOCKED, datetime.now(timezone.utc) - timedelta(minutes=1))
    gaps = detect_gaps_for_org(RuleSession([h]), uuid4())
    assert not any(g.gap_type == GapType.ACKNOWLEDGMENT_GAP for g in gaps)


@pytest.mark.parametrize("grades, damage, reason", [
    (["FAIR"], [True], "DAMAGE_REPORTED_REQUIRES_INVESTIGATION"),
    (["GOOD", "FAIR"], [False, False], "CONFLICTING_CONDITION_REPORTS"),
])
def test_unresolved_damage_and_conflicting_reports_are_detected(grades, damage, reason):
    h = handover(HandoverStatus.PENDING, datetime.now(timezone.utc) + timedelta(minutes=1))
    reports = [SimpleNamespace(condition_grade=g, damage_noted=d) for g, d in zip(grades, damage)]
    gaps = detect_gaps_for_org(RuleSession([h], reports), uuid4())
    assert [g.detection_reason for g in gaps if g.gap_type == GapType.CONDITION_GAP] == [reason]


def test_corrected_condition_evidence_stops_generating_condition_gap():
    h = handover(HandoverStatus.PENDING, datetime.now(timezone.utc) + timedelta(minutes=1))
    session = RuleSession([h], [SimpleNamespace(condition_grade="FAIR", damage_noted=True)])
    assert any(g.gap_type == GapType.CONDITION_GAP for g in detect_gaps_for_org(session, uuid4()))
    session.rows[BatteryConditionReport] = [SimpleNamespace(condition_grade="GOOD", damage_noted=False)]
    assert not any(g.gap_type == GapType.CONDITION_GAP for g in detect_gaps_for_org(session, uuid4()))


@pytest.mark.parametrize("observed, holder_type, same_station, reason", [
    ("MISSING", HolderType.STATION, True, "EXPECTED_BATTERY_MISSING"),
    ("GOOD", HolderType.STATION, False, "WRONG_STATION"),
    ("GOOD", HolderType.PERSON, False, "UNEXPECTED_BATTERY_FOUND"),
    ("DUPLICATE", HolderType.STATION, True, "DUPLICATE_OBSERVATION"),
    ("GOOD", None, False, "CUSTODY_RECORD_CONFLICT"),
])
def test_reconciliation_classifications(observed, holder_type, same_station, reason):
    station_id, other_station_id, battery_id, custody_id = (uuid4() for _ in range(4))
    rec = SimpleNamespace(id=uuid4(), battery_id=battery_id, station_id=station_id,
                          observed_condition=observed)
    custody = (SimpleNamespace(holder_type=holder_type,
                               holder_station_id=station_id if same_station else other_station_id)
               if holder_type is not None else None)

    class ReconciliationRuleSession(RuleSession):
        def scalar(self, statement):
            entity = statement.column_descriptions[0]["entity"]
            return {Battery: SimpleNamespace(current_custody_id=custody_id), CustodyRecord: custody}[entity]

    session = ReconciliationRuleSession([])
    session.rows[ReconciliationSession] = [rec]
    gaps = detect_gaps_for_org(session, uuid4())
    assert [g.detection_reason for g in gaps] == [reason]
