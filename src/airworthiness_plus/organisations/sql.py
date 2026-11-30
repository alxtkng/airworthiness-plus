"""SQL for the approvals an organisation holds (REQ-200)."""

# Run once for each organisation by ``history.sql.for_each_organisation``: an
# organisation set up before approvals were records is given the record of the
# approval it was set up with. One that has it is left as it is.
APPROVAL_FOR_EACH_ORGANISATION = """
        INSERT INTO organisations_approval (id, organisation_id, approval, reference)
        SELECT gen_random_uuid(), one.id, one.approval_type, one.approval_reference
          FROM organisations_organisation one
         WHERE one.id = organisation
           AND NOT EXISTS (SELECT 1 FROM organisations_approval held
                            WHERE held.organisation_id = one.id
                              AND held.approval = one.approval_type);
"""

# The approval an organisation was set up with and its reference are set by
# Airworthiness Limited, as the owner of the tables, and by nobody else
# (REQ-004, REQ-200). Application code never
# changes them; the database now refuses the application's role as well, so
# that a fault in the application cannot (independent review of 24 November
# 2026, finding 11). The owner is told from the application as the history
# tells them: a superuser, or the owner of the table.
CREATE_SET_UP_APPROVAL_FIXED = """
CREATE FUNCTION organisations_is_owner() RETURNS boolean
LANGUAGE sql STABLE AS $$
    SELECT (SELECT rolsuper FROM pg_roles WHERE rolname = current_user)
        OR current_user = (SELECT tableowner FROM pg_tables
                            WHERE schemaname = current_schema()
                              AND tablename = 'organisations_organisation')
$$;

CREATE FUNCTION organisations_set_up_approval_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF (NEW.approval_type IS DISTINCT FROM OLD.approval_type
        OR NEW.approval_reference IS DISTINCT FROM OLD.approval_reference)
       AND NOT organisations_is_owner() THEN
        RAISE EXCEPTION
            'Only the owner of the records changes the approval an organisation was set up with'
            USING ERRCODE = 'insufficient_privilege';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER set_up_approval_guard BEFORE UPDATE ON organisations_organisation
    FOR EACH ROW EXECUTE FUNCTION organisations_set_up_approval_guard();

CREATE FUNCTION organisations_approval_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    set_up_with text;
BEGIN
    IF organisations_is_owner() THEN
        RETURN NEW;
    END IF;
    IF NEW.approval IS DISTINCT FROM OLD.approval THEN
        RAISE EXCEPTION 'The record of an approval is never made the record of another'
            USING ERRCODE = 'insufficient_privilege';
    END IF;
    SELECT approval_type INTO set_up_with
      FROM organisations_organisation
     WHERE id = OLD.organisation_id;
    IF OLD.approval = set_up_with AND NEW.reference IS DISTINCT FROM OLD.reference THEN
        RAISE EXCEPTION
            'Only the owner of the records changes the approval an organisation was set up with'
            USING ERRCODE = 'insufficient_privilege';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER approval_guard BEFORE UPDATE ON organisations_approval
    FOR EACH ROW EXECUTE FUNCTION organisations_approval_guard();
"""

DROP_SET_UP_APPROVAL_FIXED = """
DROP TRIGGER approval_guard ON organisations_approval;
DROP FUNCTION organisations_approval_guard();
DROP TRIGGER set_up_approval_guard ON organisations_organisation;
DROP FUNCTION organisations_set_up_approval_guard();
DROP FUNCTION organisations_is_owner();
"""

# A line of the scope of work (REQ-683, REQ-684). Which of maintenance,
# management and review apply follows the approval and the class; each may
# be Yes only where the approval holds the privilege. What a line says is
# never altered, and its removal is recorded once.
CREATE_SCOPE_LINE_RULES = """
CREATE FUNCTION organisations_scope_line_rules() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    kind text;
    ended date;
    held text[];
    cao text[];
    aircraft boolean := NEW.scope_class = 'Aircraft';
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW.approval_id IS DISTINCT FROM OLD.approval_id
           OR NEW.scope_class IS DISTINCT FROM OLD.scope_class
           OR NEW.rating IS DISTINCT FROM OLD.rating
           OR NEW.limitation IS DISTINCT FROM OLD.limitation
           OR NEW.maintenance IS DISTINCT FROM OLD.maintenance
           OR NEW.management IS DISTINCT FROM OLD.management
           OR NEW.review IS DISTINCT FROM OLD.review
           OR NEW.in_scope_from IS DISTINCT FROM OLD.in_scope_from THEN
            RAISE EXCEPTION 'What a line of the scope of work says is never altered once recorded'
                USING ERRCODE = 'check_violation';
        END IF;
        IF OLD.removed_on IS NOT NULL AND NEW.removed_on IS DISTINCT FROM OLD.removed_on THEN
            RAISE EXCEPTION 'A line is removed from the scope of work once'
                USING ERRCODE = 'check_violation';
        END IF;
        RETURN NEW;
    END IF;

    SELECT approval.approval, approval.no_longer_held_on, approval.privileges,
           organisation.privileges
      INTO kind, ended, held, cao
      FROM organisations_approval approval
      JOIN organisations_organisation organisation ON organisation.id = approval.organisation_id
     WHERE approval.id = NEW.approval_id;
    IF ended IS NOT NULL THEN
        RAISE EXCEPTION 'A line of the scope of work is added to an approval held'
            USING ERRCODE = 'check_violation';
    END IF;
    IF kind = 'Part-CAMO' THEN
        IF NOT aircraft OR NEW.maintenance IS NOT NULL
           OR NEW.management IS NULL OR NEW.review IS NULL THEN
            RAISE EXCEPTION 'A Part-CAMO scope of work is of aircraft, managed and reviewed'
                USING ERRCODE = 'check_violation';
        END IF;
    ELSIF kind = 'Part-145' THEN
        IF NEW.maintenance IS NULL OR NEW.management IS NOT NULL
           OR aircraft <> (NEW.review IS NOT NULL) THEN
            RAISE EXCEPTION 'A Part-145 scope of work is of maintenance, and review of aircraft'
                USING ERRCODE = 'check_violation';
        END IF;
    ELSE
        IF NEW.maintenance IS NULL OR aircraft <> (NEW.management IS NOT NULL)
           OR aircraft <> (NEW.review IS NOT NULL) THEN
            RAISE EXCEPTION 'A Part-CAO scope is of maintenance, management and review of aircraft'
                USING ERRCODE = 'check_violation';
        END IF;
        IF (NEW.maintenance AND NOT 'Maintenance' = ANY(cao))
           OR (NEW.management AND NOT 'Continuing Airworthiness Management' = ANY(cao))
           OR (NEW.review AND NOT 'Airworthiness Review' = ANY(cao)) THEN
            RAISE EXCEPTION 'A line of the scope of work is within the privileges held, CAO.A.095'
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    IF kind IN ('Part-CAMO', 'Part-145') AND NEW.review
       AND NOT 'Airworthiness Review' = ANY(held) THEN
        RAISE EXCEPTION 'Review is within the scope only with the airworthiness review privilege'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER scope_line_rules BEFORE INSERT OR UPDATE ON organisations_scopeline
    FOR EACH ROW EXECUTE FUNCTION organisations_scope_line_rules();
"""

DROP_SCOPE_LINE_RULES = """
DROP TRIGGER scope_line_rules ON organisations_scopeline;
DROP FUNCTION organisations_scope_line_rules();
"""
