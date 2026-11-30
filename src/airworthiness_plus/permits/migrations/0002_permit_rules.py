"""Keep flight conditions and permits to their organisation, as recorded (REQ-468 to REQ-474).

The database writes what a permit keeps as it stood on the day of issue, refuses a permit
for an organisation without the privilege of CAO.A.095(d), and refuses every update.
"""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

TABLES = {
    "permits_flightconditions": (("aircraft_id", "aircraft_aircraft"),),
    "permits_attestation": (
        ("conditions_id", "permits_flightconditions"),
        ("attested_by_id", "people_person"),
        ("release_id", "releases_release"),
    ),
    "permits_permit": (
        ("aircraft_id", "aircraft_aircraft"),
        ("attestation_id", "permits_attestation"),
        ("issued_by_id", "people_person"),
    ),
    "permits_permitnotice": (("permit_id", "permits_permit"),),
}

FORWARD = """
CREATE FUNCTION permits_rules() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    found record;
BEGIN
    IF TG_TABLE_NAME = 'permits_attestation' THEN
        SELECT full_name INTO NEW.attested_by_name FROM people_person WHERE id = NEW.attested_by_id;
    ELSIF TG_TABLE_NAME = 'permits_permit' THEN
        -- CAO.A.095(d): a Part-CAO with the airworthiness review and permit to fly privileges.
        SELECT name, approval_reference, privileges INTO found
          FROM organisations_organisation WHERE id = NEW.organisation_id;
        IF NOT (found.privileges @> ARRAY['Airworthiness Review', 'Permit to Fly']::varchar[]) THEN
            RAISE EXCEPTION 'A permit to fly is issued only with the privilege of CAO.A.095(d)'
                USING ERRCODE = 'check_violation';
        END IF;
        NEW.organisation_name := found.name;
        NEW.approval_reference := found.approval_reference;
        SELECT registration, type_rating, serial_number INTO found
          FROM aircraft_aircraft WHERE id = NEW.aircraft_id;
        NEW.registration := found.registration;
        NEW.type_rating := found.type_rating;
        NEW.serial_number := found.serial_number;
        SELECT full_name INTO NEW.issued_by_name FROM people_person WHERE id = NEW.issued_by_id;
        SELECT conditions.approval_reference, conditions.aircraft_id, conditions.purpose
          INTO found
          FROM permits_attestation attestation
          JOIN permits_flightconditions conditions ON conditions.id = attestation.conditions_id
         WHERE attestation.id = NEW.attestation_id;
        IF found.aircraft_id IS DISTINCT FROM NEW.aircraft_id OR found.purpose IS DISTINCT FROM NEW.purpose THEN
            RAISE EXCEPTION 'A permit is for the aircraft and purpose of its flight conditions'
                USING ERRCODE = 'check_violation';
        END IF;
        NEW.conditions_reference := found.approval_reference;
        -- 21.A.723(a): at most 12 months.
        IF NEW.valid_to > (NEW.issued_on + interval '12 months')::date THEN
            RAISE EXCEPTION 'A permit to fly is issued for a maximum of 12 months'
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    RETURN NEW;
END
$$;
"""

REVERSE = "DROP FUNCTION permits_rules();"


def rules(table: str) -> migrations.RunSQL:
    # Names are fixed above.
    return migrations.RunSQL(
        f"""CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION history_refuse();
        CREATE TRIGGER permits_rules BEFORE INSERT ON {table}
            FOR EACH ROW EXECUTE FUNCTION permits_rules();""",
        f"""DROP TRIGGER permits_rules ON {table};
        DROP TRIGGER history_refuse_update ON {table};""",
    )


class Migration(migrations.Migration):
    dependencies = [("permits", "0001_initial")]

    operations = [
        migrations.RunSQL(
            *protect_record_table(table, privileges=("SELECT", "INSERT"), parents=parents)
        )
        for table, parents in TABLES.items()
    ]
    operations += [migrations.RunSQL(FORWARD, REVERSE)]
    operations += [rules(table) for table in TABLES]
