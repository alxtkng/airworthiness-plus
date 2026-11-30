"""Bind procedure records to the named operator and approval held on their day."""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

TABLE = "approval_procedures_externalteam"
HEADER = """
CREATE FUNCTION approval_procedures_check_header() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    SELECT organisations_approval_reference_on(a.id, NEW.dated) INTO NEW.approval_reference
      FROM organisations_approval a WHERE a.id=NEW.approval_id AND a.approval=TG_ARGV[0];
    IF NEW.approval_reference IS NULL OR NEW.dated > CURRENT_DATE THEN
        RAISE EXCEPTION 'Procedure date or approval is not valid' USING ERRCODE='check_violation';
    END IF;
    SELECT p.full_name INTO NEW.by_name FROM people_person p WHERE p.id=NEW.by_id
       AND (p.joined_on IS NULL OR p.joined_on <= NEW.dated)
       AND (p.left_on IS NULL OR p.left_on >= NEW.dated);
    IF NEW.by_name IS NULL THEN
        RAISE EXCEPTION 'Person did not belong on the recorded date' USING ERRCODE='check_violation';
    END IF;
    RETURN NEW;
END
$$;
"""


class Migration(migrations.Migration):
    dependencies = [("approval_procedures", "0003_external_team")]
    operations = [
        migrations.RunSQL(
            *protect_record_table(
                TABLE,
                privileges=("SELECT", "INSERT"),
                parents=(("approval_id", "organisations_approval"), ("by_id", "people_person")),
            )
        ),
        migrations.RunSQL(HEADER, "DROP FUNCTION approval_procedures_check_header();"),
        migrations.RunSQL(
            f"""
            CREATE TRIGGER procedure_header BEFORE INSERT ON {TABLE}
              FOR EACH ROW EXECUTE FUNCTION approval_procedures_check_header('Part-145');
            CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {TABLE}
              FOR EACH ROW EXECUTE FUNCTION history_refuse();
        """,
            f"DROP TRIGGER history_refuse_update ON {TABLE}; DROP TRIGGER procedure_header ON {TABLE};",
        ),
    ]
