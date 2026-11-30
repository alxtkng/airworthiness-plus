"""Keep maintenance check flights to their organisation, as recorded (REQ-484 to REQ-488).

The database refuses a flight before completion that does not rest on a certificate after
incomplete maintenance, a flight under a permit of another aircraft, and every update.
"""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

TABLES = {
    "check_flights_checkflight": (
        ("aircraft_id", "aircraft_aircraft"),
        ("release_id", "releases_release"),
        ("permit_id", "permits_permit"),
    ),
    "check_flights_checkflightresult": (
        ("flight_id", "check_flights_checkflight"),
        ("final_release_id", "releases_release"),
        ("defect_id", "defects_defect"),
    ),
}

FORWARD = """
CREATE FUNCTION check_flight_rules() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'check_flights_checkflight' THEN
        -- GM1 ML.A.301(f)(b)(1): before completion, on a certificate after incomplete maintenance.
        IF NEW.scenario = 'Maintenance Data Requires a Flight Before Completion' AND NOT EXISTS (
            SELECT 1 FROM releases_release WHERE id = NEW.release_id AND incomplete) THEN
            RAISE EXCEPTION 'A flight before completion rests on a certificate after incomplete maintenance'
                USING ERRCODE = 'check_violation';
        END IF;
        IF NEW.permit_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM permits_permit WHERE id = NEW.permit_id AND aircraft_id = NEW.aircraft_id) THEN
            RAISE EXCEPTION 'A check flight flies under a permit of its own aircraft'
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    RETURN NEW;
END
$$;
"""

REVERSE = "DROP FUNCTION check_flight_rules();"


def rules(table: str) -> migrations.RunSQL:
    # Names are fixed above.
    return migrations.RunSQL(
        f"""CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION history_refuse();
        CREATE TRIGGER check_flight_rules BEFORE INSERT ON {table}
            FOR EACH ROW EXECUTE FUNCTION check_flight_rules();""",
        f"""DROP TRIGGER check_flight_rules ON {table};
        DROP TRIGGER history_refuse_update ON {table};""",
    )


class Migration(migrations.Migration):
    dependencies = [("check_flights", "0001_initial")]

    operations = [
        migrations.RunSQL(
            *protect_record_table(table, privileges=("SELECT", "INSERT"), parents=parents)
        )
        for table, parents in TABLES.items()
    ]
    operations += [migrations.RunSQL(FORWARD, REVERSE)]
    operations += [rules(table) for table in TABLES]
