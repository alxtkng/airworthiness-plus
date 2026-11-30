"""Keep fabricated parts to their organisation, as recorded (REQ-475 to REQ-478).

The database writes the names a record keeps, refuses an inspection by whoever fabricated
the part or dated before it, and refuses every update.
"""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

TABLES = {
    "fabrication_fabricationscope": (("approval_id", "organisations_approval"),),
    "fabrication_fabricatedpart": (
        ("scope_id", "fabrication_fabricationscope"),
        ("package_id", "planning_workpackage"),
        ("fabricated_by_id", "people_person"),
    ),
    "fabrication_fabricationinspection": (
        ("part_id", "fabrication_fabricatedpart"),
        ("inspector_id", "people_person"),
    ),
}

FORWARD = """
CREATE FUNCTION fabrication_rules() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    found record;
BEGIN
    IF TG_TABLE_NAME = 'fabrication_fabricatedpart' THEN
        SELECT full_name INTO NEW.fabricated_by_name FROM people_person WHERE id = NEW.fabricated_by_id;
        IF EXISTS (SELECT 1 FROM fabrication_fabricationscope
                    WHERE id = NEW.scope_id AND listed_on > NEW.fabricated_on) THEN
            RAISE EXCEPTION 'A part is fabricated only within the kinds the exposition lists'
                USING ERRCODE = 'check_violation';
        END IF;
    ELSIF TG_TABLE_NAME = 'fabrication_fabricationinspection' THEN
        SELECT fabricated_by_id, fabricated_on INTO found
          FROM fabrication_fabricatedpart WHERE id = NEW.part_id;
        -- AMC1 145.A.42(b)(iii)(i): inspected separately; by another person (ours).
        IF found.fabricated_by_id = NEW.inspector_id OR found.fabricated_on > NEW.inspected_on THEN
            RAISE EXCEPTION 'A fabricated part is inspected afterwards, by another person'
                USING ERRCODE = 'check_violation';
        END IF;
        SELECT full_name INTO NEW.inspector_name FROM people_person WHERE id = NEW.inspector_id;
    END IF;
    RETURN NEW;
END
$$;
"""

REVERSE = "DROP FUNCTION fabrication_rules();"


def rules(table: str) -> migrations.RunSQL:
    # Names are fixed above.
    return migrations.RunSQL(
        f"""CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION history_refuse();
        CREATE TRIGGER fabrication_rules BEFORE INSERT ON {table}
            FOR EACH ROW EXECUTE FUNCTION fabrication_rules();""",
        f"""DROP TRIGGER fabrication_rules ON {table};
        DROP TRIGGER history_refuse_update ON {table};""",
    )


class Migration(migrations.Migration):
    dependencies = [("fabrication", "0001_initial")]

    operations = [
        migrations.RunSQL(
            *protect_record_table(table, privileges=("SELECT", "INSERT"), parents=parents)
        )
        for table, parents in TABLES.items()
    ]
    operations += [migrations.RunSQL(FORWARD, REVERSE)]
    operations += [rules(table) for table in TABLES]
