"""Keep alternative tooling and tooling needs to their organisation, as made (REQ-464 to REQ-467).

The service refuses what these refuse; the database refuses it too, whoever asks.
"""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

TABLES = {
    "tooling_alternativetoolassessment": (
        ("approval_id", "organisations_approval"),
        ("assessor_id", "people_person"),
    ),
    "tooling_alternativetoolstep": (
        ("assessment_id", "tooling_alternativetoolassessment"),
        ("tool_id", "tooling_tool"),
    ),
    "tooling_alternativetooldecision": (("assessment_id", "tooling_alternativetoolassessment"),),
    "tooling_toolingevaluation": (
        ("approval_id", "organisations_approval"),
        ("evaluator_id", "people_person"),
    ),
    "tooling_toolingneed": (
        ("evaluation_id", "tooling_toolingevaluation"),
        ("tool_id", "tooling_tool"),
        ("assessment_id", "tooling_alternativetoolassessment"),
    ),
}

FORWARD = """
CREATE FUNCTION tooling_assessment_rules() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    found record;
BEGIN
    IF TG_TABLE_NAME = 'tooling_alternativetoolassessment' THEN
        SELECT full_name, licence INTO found FROM people_person WHERE id = NEW.assessor_id;
        NEW.assessor_name := found.full_name;
        NEW.assessor_licence := found.licence;
    ELSIF TG_TABLE_NAME = 'tooling_toolingevaluation' THEN
        SELECT full_name INTO NEW.evaluator_name FROM people_person WHERE id = NEW.evaluator_id;
    ELSIF TG_TABLE_NAME = 'tooling_alternativetoolstep' THEN
        IF EXISTS (SELECT 1 FROM tooling_alternativetooldecision
                    WHERE assessment_id = NEW.assessment_id) THEN
            RAISE EXCEPTION 'A decided assessment takes no further step'
                USING ERRCODE = 'check_violation';
        END IF;
    ELSIF TG_TABLE_NAME = 'tooling_alternativetooldecision' THEN
        -- CAO.A.050(a)(1), 145.A.40(a): released only once every step is satisfactory.
        IF NEW.outcome = 'Released' AND (
            SELECT count(*) FROM tooling_alternativetoolstep
             WHERE assessment_id = NEW.assessment_id AND satisfactory) < 7 THEN
            RAISE EXCEPTION 'An alternative tool is released only with every step satisfactory'
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    RETURN NEW;
END
$$;
"""

REVERSE = "DROP FUNCTION tooling_assessment_rules();"


def rules(table: str) -> migrations.RunSQL:
    # Names are fixed above.
    return migrations.RunSQL(
        f"""CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION history_refuse();
        CREATE TRIGGER tooling_assessment_rules BEFORE INSERT ON {table}
            FOR EACH ROW EXECUTE FUNCTION tooling_assessment_rules();""",
        f"""DROP TRIGGER tooling_assessment_rules ON {table};
        DROP TRIGGER history_refuse_update ON {table};""",
    )


class Migration(migrations.Migration):
    dependencies = [("tooling", "0009_tooling_assessments")]

    operations = [
        migrations.RunSQL(
            *protect_record_table(table, privileges=("SELECT", "INSERT"), parents=parents)
        )
        for table, parents in TABLES.items()
    ]
    operations += [migrations.RunSQL(FORWARD, REVERSE)]
    operations += [rules(table) for table in TABLES]
