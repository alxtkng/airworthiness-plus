"""Keep minimum equipment lists to their organisation, as recorded (REQ-479 to REQ-483).

The database refuses a deferral linked to anything but a deferral under the list, to an
item of another aircraft or chapter, and every update.
"""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

TABLES = {
    "equipment_lists_equipmentlist": (("aircraft_id", "aircraft_aircraft"),),
    "equipment_lists_listnotice": (("equipment_list_id", "equipment_lists_equipmentlist"),),
    "equipment_lists_equipmentitem": (("equipment_list_id", "equipment_lists_equipmentlist"),),
    "equipment_lists_listdeferral": (
        ("defect_id", "defects_defect"),
        ("item_id", "equipment_lists_equipmentitem"),
    ),
}

FORWARD = """
CREATE FUNCTION equipment_list_rules() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'equipment_lists_listdeferral' THEN
        -- ML.A.403(b)(2): the pilot defers under the list of this aircraft.
        IF NOT EXISTS (
            SELECT 1 FROM defects_defect defect
              JOIN equipment_lists_equipmentitem item ON item.id = NEW.item_id
              JOIN equipment_lists_equipmentlist list ON list.id = item.equipment_list_id
             WHERE defect.id = NEW.defect_id
               AND defect.decision = 'Deferred'
               AND defect.basis = 'Pilot-in-Command, Minimum Equipment List'
               AND list.aircraft_id = defect.aircraft_id
               AND item.chapter = defect.chapter
               AND (item.interval_days IS NULL
                    OR defect.limit_on <= defect.found_on + item.interval_days)
        ) THEN
            RAISE EXCEPTION 'A deferral is linked only to an item of its aircraft''s list that allows it'
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    RETURN NEW;
END
$$;
"""

REVERSE = "DROP FUNCTION equipment_list_rules();"


def rules(table: str) -> migrations.RunSQL:
    # Names are fixed above.
    return migrations.RunSQL(
        f"""CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION history_refuse();
        CREATE TRIGGER equipment_list_rules BEFORE INSERT ON {table}
            FOR EACH ROW EXECUTE FUNCTION equipment_list_rules();""",
        f"""DROP TRIGGER equipment_list_rules ON {table};
        DROP TRIGGER history_refuse_update ON {table};""",
    )


class Migration(migrations.Migration):
    dependencies = [("equipment_lists", "0001_initial")]

    operations = [
        migrations.RunSQL(
            *protect_record_table(table, privileges=("SELECT", "INSERT"), parents=parents)
        )
        for table, parents in TABLES.items()
    ]
    operations += [migrations.RunSQL(FORWARD, REVERSE)]
    operations += [rules(table) for table in TABLES]
