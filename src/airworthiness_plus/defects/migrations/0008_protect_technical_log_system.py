"""Keep the technical log system and flight details to their organisation (REQ-489 to REQ-494)."""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

TABLES = {
    "defects_technicallogsystem": (("aircraft_id", "aircraft_aircraft"),),
    "defects_flightdetail": (("flight_id", "defects_flightevent"),),
}


def refuse_update(table: str) -> migrations.RunSQL:
    # Names are fixed above.
    return migrations.RunSQL(
        f"""CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION history_refuse();""",
        f"DROP TRIGGER history_refuse_update ON {table};",
    )


class Migration(migrations.Migration):
    dependencies = [("defects", "0007_technical_log_system")]

    operations = [
        migrations.RunSQL(
            *protect_record_table(table, privileges=("SELECT", "INSERT"), parents=parents)
        )
        for table, parents in TABLES.items()
    ]
    operations += [refuse_update(table) for table in TABLES]
