"""Keep data inaccuracy reports to their organisation, as recorded (REQ-741, REQ-742).

The database writes the approval reference and the names a record keeps, refuses a report
under any approval but a Part-145 held on the day it was found, refuses a clarification
before the author was told, and refuses every update.
"""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

TABLES = {
    "approval_procedures_datainaccuracy": (
        ("approval_id", "organisations_approval"),
        ("data_set_id", "maintenance_data_dataset"),
        ("package_id", "planning_workpackage"),
        ("found_by_id", "people_person"),
    ),
    "approval_procedures_datainaccuracyfollowup": (
        ("report_id", "approval_procedures_datainaccuracy"),
        ("by_id", "people_person"),
    ),
}

FORWARD = """
CREATE FUNCTION approval_procedures_inaccuracy_rules() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    found record;
BEGIN
    IF TG_TABLE_NAME = 'approval_procedures_datainaccuracy' THEN
        -- 145.A.45(c) is a Part-145 rule: the report is made under that approval.
        IF NOT EXISTS (SELECT 1 FROM organisations_approval
                        WHERE id = NEW.approval_id AND approval = 'Part-145') THEN
            RAISE EXCEPTION 'A data inaccuracy report is made under a Part-145 approval'
                USING ERRCODE = 'check_violation';
        END IF;
        NEW.approval_reference := organisations_approval_reference_on(NEW.approval_id, NEW.found_on);
        IF NEW.approval_reference IS NULL THEN
            RAISE EXCEPTION 'The Part-145 approval was not held on the day the data was found'
                USING ERRCODE = 'check_violation';
        END IF;
        SELECT full_name INTO NEW.found_by_name FROM people_person WHERE id = NEW.found_by_id;
    ELSE
        SELECT found_on INTO found FROM approval_procedures_datainaccuracy WHERE id = NEW.report_id;
        IF NEW.dated < found.found_on THEN
            RAISE EXCEPTION 'A follow-up is not before the data was found wrong'
                USING ERRCODE = 'check_violation';
        END IF;
        -- AMC1 145.A.45(c) point 1: the author is told, then clarifies.
        IF NEW.kind = 'Clarified by the Author' AND NOT EXISTS (
            SELECT 1 FROM approval_procedures_datainaccuracyfollowup
             WHERE report_id = NEW.report_id AND kind = 'Notified to the Author'
               AND dated <= NEW.dated) THEN
            RAISE EXCEPTION 'The author is told before the clarification is recorded'
                USING ERRCODE = 'check_violation';
        END IF;
        SELECT full_name INTO NEW.by_name FROM people_person WHERE id = NEW.by_id;
    END IF;
    RETURN NEW;
END
$$;
"""

REVERSE = "DROP FUNCTION approval_procedures_inaccuracy_rules();"


def rules(table: str) -> migrations.RunSQL:
    # Names are fixed above.
    return migrations.RunSQL(
        f"""CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION history_refuse();
        CREATE TRIGGER approval_procedures_rules BEFORE INSERT ON {table}
            FOR EACH ROW EXECUTE FUNCTION approval_procedures_inaccuracy_rules();""",
        f"""DROP TRIGGER approval_procedures_rules ON {table};
        DROP TRIGGER history_refuse_update ON {table};""",
    )


class Migration(migrations.Migration):
    dependencies = [
        ("approval_procedures", "0001_initial"),
        ("history", "0005_certification_evidence_in_exports"),
    ]

    operations = [
        migrations.RunSQL(
            *protect_record_table(table, privileges=("SELECT", "INSERT"), parents=parents)
        )
        for table, parents in TABLES.items()
    ]
    operations += [migrations.RunSQL(FORWARD, REVERSE)]
    operations += [rules(table) for table in TABLES]
