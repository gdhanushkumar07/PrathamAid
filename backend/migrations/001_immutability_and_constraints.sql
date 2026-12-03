-- PrathamAid PostgreSQL 16 Immutability & Integrity Constraints (PRD Section 9.6)

CREATE OR REPLACE FUNCTION deny_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Clinical and audit tables are append-only: % on % is prohibited', TG_OP, TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_events_immutable ON audit_events;
CREATE TRIGGER trg_audit_events_immutable
    BEFORE UPDATE OR DELETE ON audit_events
    FOR EACH ROW EXECUTE FUNCTION deny_mutation();

DROP TRIGGER IF EXISTS trg_intake_versions_immutable ON intake_versions;
CREATE TRIGGER trg_intake_versions_immutable
    BEFORE UPDATE OR DELETE ON intake_versions
    FOR EACH ROW EXECUTE FUNCTION deny_mutation();

DROP TRIGGER IF EXISTS trg_triage_decisions_immutable ON triage_decisions;
CREATE TRIGGER trg_triage_decisions_immutable
    BEFORE DELETE ON triage_decisions
    FOR EACH ROW EXECUTE FUNCTION deny_mutation();

CREATE INDEX IF NOT EXISTS idx_queue_waiting_priority
    ON queue_entries (effective_priority, enqueued_at)
    WHERE status = 'waiting';
