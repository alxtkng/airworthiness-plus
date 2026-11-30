"""Protect the signed source that identifies the aircraft certificate in Section 2."""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table


class Migration(migrations.Migration):
    dependencies = [("defects", "0009_technical_log_current_release")]

    operations = [
        migrations.RunSQL(
            *protect_record_table(
                "defects_technicallogrelease",
                privileges=("SELECT", "INSERT"),
                parents=(("release_id", "releases_release"),),
            )
        ),
        migrations.RunSQL(
            """CREATE TRIGGER history_refuse_update BEFORE UPDATE ON defects_technicallogrelease
               FOR EACH ROW EXECUTE FUNCTION history_refuse();""",
            "DROP TRIGGER history_refuse_update ON defects_technicallogrelease;",
        ),
    ]
