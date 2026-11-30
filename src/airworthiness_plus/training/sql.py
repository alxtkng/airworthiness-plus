"""SQL of the training migrations, kept apart so that a test can run it again."""

from airworthiness_plus.history.sql import for_each_organisation

# Each Phase 2 record whose subject is one of the board's, in any case, becomes
# a recurrent session with its own renewal date (migration training 0002). A
# record already copied is not copied again.
COPY = for_each_organisation(
    """
        INSERT INTO training_trainingrecord
            (id, organisation_id, person_id, subject, stage, completed_on,
             evidence_reference, delivered_by, due_on)
        SELECT gen_random_uuid(), old.organisation_id, old.person_id, subjects.key,
               'Recurrent', old.completed_on, old.evidence_reference, '', old.due_on
        FROM people_recurrenttraining old
        JOIN (VALUES ('human_factors', 'human factors'),
                     ('ewis', 'electrical wiring interconnection system'),
                     ('fuel_tank_safety', 'fuel tank safety'),
                     ('continuation', 'continuation training'))
             AS subjects(key, title) ON lower(btrim(old.subject)) = subjects.title
        ON CONFLICT DO NOTHING;
"""
)
