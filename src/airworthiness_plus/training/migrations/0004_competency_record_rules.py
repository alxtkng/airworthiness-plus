from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

PERSON = ("person_id", "people_person")
ASSESSMENT = ("assessment_id", "training_assessment")


class Migration(migrations.Migration):
    dependencies = [("training", "0003_competency_assessments")]
    operations = [
        migrations.RunSQL(*protect_record_table("training_assessmentstandard")),
        migrations.RunSQL(
            *protect_record_table(
                "training_assessment", parents=(PERSON, ("assessor_id", "people_person"))
            )
        ),
        migrations.RunSQL(*protect_record_table("training_supportmeasure", parents=(ASSESSMENT,))),
        migrations.RunSQL(
            *protect_record_table(
                "training_abilitychange",
                parents=(PERSON, ASSESSMENT),
                privileges=("SELECT", "INSERT"),
            )
        ),
        migrations.RunSQL(
            """
            CREATE FUNCTION protect_signed_assessment() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
              IF OLD.evidence_reference <> '' THEN RAISE EXCEPTION 'An earlier assessment is sealed'; END IF;
              IF OLD.assessor_signed_on IS NOT NULL AND (
                 OLD.candidate_signed_on IS NOT NULL OR NEW.candidate_signed_on IS NULL OR
                 (to_jsonb(OLD) - ARRAY['candidate_signed_on','candidate_feedback','revision'])
                    IS DISTINCT FROM
                 (to_jsonb(NEW) - ARRAY['candidate_signed_on','candidate_feedback','revision'])
              ) THEN RAISE EXCEPTION 'A signed assessment is sealed'; END IF;
              RETURN NEW;
            END; $$;
            CREATE TRIGGER seal_signed_assessment BEFORE UPDATE ON training_assessment
            FOR EACH ROW EXECUTE FUNCTION protect_signed_assessment();
            """,
            "DROP TRIGGER seal_signed_assessment ON training_assessment; DROP FUNCTION protect_signed_assessment();",
        ),
    ]
