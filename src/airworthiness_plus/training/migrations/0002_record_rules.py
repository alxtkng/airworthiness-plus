"""Put the training tables under the record rules, and carry the Phase 2 records over.

A completion is added and never changed (REQ-581). A cycle, an exemption
and a booking are changed in place, with every change in their history.

Each record of ``people_recurrenttraining`` whose subject is one of the
board's subjects, written in any case, is copied into
``training_trainingrecord`` as a recurrent session with its own renewal
date, organisation by organisation as ADR-0002 sets out. The Phase 2 table
is kept as it is and is no longer written; a record whose subject is not
one of the board's stays there alone and is still shown on the person's
page. It cannot be reversed by deleting, so the reverse leaves the copies.
"""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table
from airworthiness_plus.training.sql import COPY

PERSON = (("person_id", "people_person"),)


class Migration(migrations.Migration):
    dependencies = [
        ("training", "0001_initial"),
        ("people", "0009_maintenance_authorisation_withdrawal"),
    ]

    operations = [
        migrations.RunSQL(*protect_record_table("training_trainingcycle")),
        migrations.RunSQL(
            *protect_record_table(
                "training_trainingrecord", privileges=("SELECT", "INSERT"), parents=PERSON
            )
        ),
        migrations.RunSQL(*protect_record_table("training_trainingexemption", parents=PERSON)),
        migrations.RunSQL(*protect_record_table("training_trainingbooking", parents=PERSON)),
        migrations.RunSQL(COPY, migrations.RunSQL.noop),
    ]
