"""Hold quarantine records to their organisation, keep them as made, and check their rules.

The service refuses what these refuse; the database refuses it too, whoever asks
(REQ-460 to REQ-463, ADR-0002).
"""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

TABLES = {
    "logistics_quarantineitem": (
        ("location_id", "logistics_storelocation"),
        ("receipt_id", "logistics_receipt"),
        ("aircraft_id", "aircraft_aircraft"),
    ),
    "logistics_quarantineresponsibility": (("person_id", "people_person"),),
    "logistics_quarantineresponsibilityend": (
        ("responsibility_id", "logistics_quarantineresponsibility"),
    ),
    "logistics_quarantinedecision": (
        ("item_id", "logistics_quarantineitem"),
        ("decided_by_id", "people_person"),
        ("responsibility_id", "logistics_quarantineresponsibility"),
    ),
    "logistics_quarantinecompletion": (
        ("item_id", "logistics_quarantineitem"),
        ("decision_id", "logistics_quarantinedecision"),
    ),
}

FORWARD = """
CREATE FUNCTION logistics_quarantine_rules() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    found record;
    item record;
    latest uuid;
BEGIN
    IF TG_TABLE_NAME = 'logistics_quarantineitem' THEN
        -- CAO.A.030(b); AMC1 CAO.A.030(k), (n): a secure quarantine location for components.
        SELECT kind, secure, holds_components, name INTO found
          FROM logistics_storelocation WHERE id = NEW.location_id;
        IF found.kind IS DISTINCT FROM 'Quarantine' OR NOT found.secure
           OR NOT found.holds_components THEN
            PERFORM logistics_refuse('An item in quarantine is kept in a secure quarantine location');
        END IF;
        NEW.location_name := found.name;
    ELSIF TG_TABLE_NAME = 'logistics_quarantineresponsibility' THEN
        SELECT full_name INTO NEW.person_name FROM people_person WHERE id = NEW.person_id;
    ELSIF TG_TABLE_NAME = 'logistics_quarantinedecision' THEN
        SELECT classification INTO item FROM logistics_quarantineitem WHERE id = NEW.item_id;
        IF EXISTS (SELECT 1 FROM logistics_quarantinecompletion WHERE item_id = NEW.item_id) THEN
            PERFORM logistics_refuse('An item no longer in quarantine takes no decision');
        END IF;
        -- ML.A.504(b), (d), (e): what each class may become.
        IF item.classification = 'Unserviceable' AND NEW.decision NOT IN
             ('Maintain', 'Store', 'Mutilate', 'Transfer Custody to the Owner', 'Return to Supplier')
           OR item.classification = 'Unsalvageable' AND NEW.decision NOT IN
             ('Maintain', 'Store', 'Mutilate', 'Transfer for Training or Research') THEN
            PERFORM logistics_refuse('This decision is not one for an item of this class');
        END IF;
        -- ML.A.504(c): an unsalvageable item re-enters only on an extended limit or approved repair.
        IF (item.classification = 'Unsalvageable' AND NEW.decision = 'Maintain')
           IS DISTINCT FROM (NEW.reentry_basis <> '') THEN
            PERFORM logistics_refuse('Maintaining an unsalvageable item needs its extended limit or approved repair');
        END IF;
        -- AMC1 CAO.A.030(m)(1), (n): decided by the person named for it on the day.
        IF NOT EXISTS (
            SELECT 1 FROM logistics_quarantineresponsibility named
             WHERE named.id = NEW.responsibility_id
               AND named.person_id = NEW.decided_by_id
               AND named.starts_on <= NEW.decided_on
               AND named.duty = CASE item.classification
                   WHEN 'Unserviceable' THEN 'Decision on Unserviceable Components'
                   ELSE 'Unsalvageable Components and Final Disposal' END
               AND NOT EXISTS (
                   SELECT 1 FROM logistics_quarantineresponsibilityend gone
                    WHERE gone.responsibility_id = named.id AND gone.ends_on < NEW.decided_on)
        ) THEN
            PERFORM logistics_refuse('The decision is made by the person named for it on the day');
        END IF;
        SELECT full_name, licence INTO found FROM people_person WHERE id = NEW.decided_by_id;
        NEW.decided_by_name := found.full_name;
        NEW.decided_by_licence := found.licence;
    ELSIF TG_TABLE_NAME = 'logistics_quarantinecompletion' THEN
        SELECT id INTO latest FROM logistics_quarantinedecision
         WHERE item_id = NEW.item_id
         ORDER BY decided_on DESC, recorded_at DESC, id DESC LIMIT 1;
        IF latest IS DISTINCT FROM NEW.decision_id THEN
            PERFORM logistics_refuse('What was done carries out the decision that stands');
        END IF;
        IF EXISTS (SELECT 1 FROM logistics_quarantinedecision
                    WHERE id = NEW.decision_id AND (decision = 'Store' OR decided_on > NEW.completed_on)) THEN
            PERFORM logistics_refuse('A decision to store is not done, and nothing is done before it is decided');
        END IF;
        IF EXISTS (SELECT 1 FROM logistics_quarantinedecision
                    WHERE id = NEW.decision_id AND decision = 'Transfer Custody to the Owner')
           AND NEW.record_reference = '' THEN
            PERFORM logistics_refuse('A transfer of custody to the owner is documented in the aircraft records');
        END IF;
    END IF;
    RETURN NEW;
END
$$;
"""

REVERSE = "DROP FUNCTION logistics_quarantine_rules();"


def rules(table: str) -> migrations.RunSQL:
    # Names are fixed above.
    return migrations.RunSQL(
        f"""CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION history_refuse();
        CREATE TRIGGER quarantine_rules BEFORE INSERT ON {table}
            FOR EACH ROW EXECUTE FUNCTION logistics_quarantine_rules();""",
        f"""DROP TRIGGER quarantine_rules ON {table};
        DROP TRIGGER history_refuse_update ON {table};""",
    )


class Migration(migrations.Migration):
    dependencies = [("logistics", "0012_quarantine_records")]

    operations = [
        migrations.RunSQL(
            *protect_record_table(table, privileges=("SELECT", "INSERT"), parents=parents)
        )
        for table, parents in TABLES.items()
    ]
    operations += [migrations.RunSQL(FORWARD, REVERSE)]
    operations += [rules(table) for table in TABLES]
