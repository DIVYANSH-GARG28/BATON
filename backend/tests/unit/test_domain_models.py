from app.models import Base


EXPECTED_TABLES = {
    "organizations",
    "users",
    "user_sessions",
    "organization_memberships",
    "stations",
    "station_assignments",
    "fleets",
    "vehicles",
    "batteries",
    "custody_records",
    "custody_events",
    "handovers",
    "handover_acknowledgments",
    "verification_signals",
    "battery_condition_reports",
    "evidence_files",
    "evidence_references",
    "incidents",
    "incident_actions",
    "investigation_steps",
    "reconciliation_sessions",
    "custody_gaps",
    "agent_runs",
    "agent_tool_calls",
    "approval_requests",
    "audit_logs",
    "integration_events",
    "outbox_events",
    "idempotency_records",
}


def test_all_domain_tables_registered():
    actual = set(Base.metadata.tables.keys())
    assert EXPECTED_TABLES.issubset(actual)
    assert len(actual) == len(EXPECTED_TABLES)


def test_custody_records_constraints_and_indexes():
    table = Base.metadata.tables["custody_records"]
    ck_names = {c.name for c in table.constraints if c.name}
    idx_names = {i.name for i in table.indexes if i.name}
    fk_names = {fk.name for fk in table.foreign_keys if fk.name}

    assert "ck_custody_holder_exclusivity" in ck_names
    assert "uq_custody_active_per_battery" in idx_names
    assert "fk_custody_org_station" in fk_names
    assert "fk_custody_org_fleet" in fk_names
    assert "fk_custody_org_vehicle" in fk_names


def test_handovers_proposed_destination_and_constraints():
    table = Base.metadata.tables["handovers"]
    cols = set(table.columns.keys())
    for required in (
        "proposed_holder_type",
        "proposed_holder_user_id",
        "proposed_holder_station_id",
        "proposed_accountable_org_id",
        "proposed_fleet_id",
        "proposed_vehicle_id",
        "idempotency_key",
    ):
        assert required in cols

    ck_names = {c.name for c in table.constraints if c.name}
    uq_names = {c.name for c in table.constraints if c.name}
    assert "ck_handover_proposed_holder_exclusivity" in ck_names
    assert "uq_handovers_org_idempotency" in uq_names


def test_custody_gaps_entity_and_uniqueness():
    table = Base.metadata.tables["custody_gaps"]
    cols = set(table.columns.keys())
    for required in (
        "id",
        "organization_id",
        "battery_id",
        "incident_id",
        "handover_id",
        "gap_type",
        "severity",
        "status",
        "detection_reason",
        "source_references",
        "detected_at",
        "resolved_at",
        "created_at",
    ):
        assert required in cols

    idx_names = {i.name for i in table.indexes if i.name}
    assert "uq_custody_gaps_active_condition" in idx_names


def test_batteries_and_idempotency_constraints():
    batteries = Base.metadata.tables["batteries"]
    b_constraints = {c.name for c in batteries.constraints if c.name}
    assert "uq_batteries_org_serial" in b_constraints
    assert "uq_batteries_org_qr" in b_constraints

    idem = Base.metadata.tables["idempotency_records"]
    i_constraints = {c.name for c in idem.constraints if c.name}
    assert "uq_idempotency_org_scope_key" in i_constraints
