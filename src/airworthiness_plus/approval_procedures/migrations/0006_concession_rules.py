"""Protect concession evidence and enforce the chronology even for direct writes."""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

CASE = "approval_procedures_concession"
STEP = "approval_procedures_concessionstep"
PARENTS = (("approval_id", "organisations_approval"), ("by_id", "people_person"))
RULES = """
CREATE FUNCTION approval_procedures_concession_step_order() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    started date;
    prior record;
BEGIN
    SELECT dated INTO STRICT started FROM approval_procedures_concession WHERE id=NEW.case_id;
    NEW.position := CASE NEW.kind
            WHEN 'Internally Validated' THEN 1
            WHEN 'Approved by the Civil Aviation Authority' THEN 2
            WHEN 'Refused by the Civil Aviation Authority' THEN 2
            WHEN 'Follow-Up Completed' THEN 3
        ELSE 0 END;
    IF NEW.position < 1 OR NEW.dated < started THEN
        RAISE EXCEPTION 'Invalid step or event date' USING ERRCODE='check_violation';
    END IF;
    IF NEW.position > 1 THEN
        SELECT kind, dated INTO prior FROM approval_procedures_concessionstep
          WHERE case_id=NEW.case_id AND position=NEW.position-1;
        IF NOT FOUND OR NEW.dated < prior.dated OR NOT (CASE NEW.position
            WHEN 2 THEN prior.kind IN ('Internally Validated')
            WHEN 3 THEN prior.kind IN ('Approved by the Civil Aviation Authority')
            ELSE false END) THEN
            RAISE EXCEPTION 'Required previous decision is missing or dated later'
              USING ERRCODE='check_violation';
        END IF;
    END IF;
    RETURN NEW;
END
$$;
"""


class Migration(migrations.Migration):
    dependencies = [("approval_procedures", "0005_concessions")]
    operations = [
        migrations.RunSQL(
            *protect_record_table(CASE, privileges=("SELECT", "INSERT"), parents=PARENTS)
        ),
        migrations.RunSQL(
            *protect_record_table(
                STEP, privileges=("SELECT", "INSERT"), parents=(*PARENTS, ("case_id", CASE))
            )
        ),
        migrations.RunSQL(RULES, "DROP FUNCTION approval_procedures_concession_step_order();"),
        migrations.RunSQL(
            """
            CREATE TRIGGER procedure_step_order BEFORE INSERT ON approval_procedures_concessionstep
            FOR EACH ROW EXECUTE FUNCTION approval_procedures_concession_step_order();
        """,
            "DROP TRIGGER procedure_step_order ON approval_procedures_concessionstep;",
        ),
    ]
    operations += [
        migrations.RunSQL(
            f"""
        CREATE TRIGGER procedure_header BEFORE INSERT ON {table}
          FOR EACH ROW EXECUTE FUNCTION approval_procedures_check_header('Part-145');
        CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table}
          FOR EACH ROW EXECUTE FUNCTION history_refuse();
    """,
            f"DROP TRIGGER history_refuse_update ON {table}; DROP TRIGGER procedure_header ON {table};",
        )
        for table in (CASE, STEP)
    ]
