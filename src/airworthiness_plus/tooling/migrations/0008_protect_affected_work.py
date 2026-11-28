"""Protect and link the investigation evidence under the record rules."""

from django.db import migrations

from airworthiness_plus.history.sql import protect_record_table

CASE = ("case_id", "tooling_toolimpactcase")
SEARCH = ("search_id", "tooling_impactsearch")
CANDIDATE = ("candidate_id", "tooling_impactcandidate")
DELEGATION = ("delegation_id", "tooling_tooldelegation")
WORK = "programme_workdone"
TABLES = {
    "tooling_impactsearch": (CASE, DELEGATION),
    "tooling_impactcandidate": (
        CASE,
        SEARCH,
        ("use_id", "tooling_tooluse"),
        ("issue_id", "tooling_toolissue"),
        ("claim_id", "tooling_historicaltoolclaim"),
        ("work_id", WORK),
    ),
    "tooling_impactdisposition": (
        CANDIDATE,
        DELEGATION,
        ("reference_tool_id", "tooling_calibrationreinstatement"),
        ("corrective_work_id", WORK),
    ),
    "tooling_impactfollowup": (CANDIDATE, DELEGATION),
    "tooling_impactfollowupevidence": (
        ("follow_up_id", "tooling_impactfollowup"),
        DELEGATION,
        ("work_id", WORK),
        ("release_id", "releases_release"),
    ),
    "tooling_impacttransition": (CASE, SEARCH, DELEGATION),
}
SIGNED = {
    name: (
        "ImpactClose" if name == "tooling_impacttransition" else "ImpactReview",
        "case_id"
        if name in {"tooling_impactsearch", "tooling_impacttransition"}
        else "follow_up_id"
        if name == "tooling_impactfollowupevidence"
        else "candidate_id",
    )
    for name in TABLES
    if name != "tooling_impactcandidate"
}

FORWARD = """
CREATE FUNCTION tooling_check_impact_source() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog, public, pg_temp AS $$
DECLARE disputed_tool uuid;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM tooling_impactsearch s
        WHERE s.id=NEW.search_id AND s.case_id=NEW.case_id) THEN
        RAISE check_violation USING MESSAGE='Affected-work search must belong to the case';
    END IF;
    IF TG_TABLE_NAME = 'tooling_impactcandidate' THEN
        SELECT o.tool_id INTO disputed_tool
        FROM tooling_toolimpactcase c JOIN tooling_calibrationorder o ON c.order_id=o.id
        WHERE c.id=NEW.case_id;
        IF (NEW.issue_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM tooling_toolissue i WHERE i.id=NEW.issue_id AND i.tool_id=disputed_tool
        )) OR (NEW.use_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM tooling_tooluse u JOIN tooling_toolissue i ON u.issue_id=i.id
            WHERE u.id=NEW.use_id AND i.tool_id=disputed_tool
        )) OR (NEW.claim_id IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM tooling_historicaltoolclaim c WHERE c.id=NEW.claim_id AND c.tool_id=disputed_tool
        )) THEN
            RAISE check_violation USING MESSAGE='Affected-work source must concern the implicated tool';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE FUNCTION tooling_check_impact_signer() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog, public, pg_temp AS $$
DECLARE affected_case uuid;
BEGIN
    IF TG_ARGV[1] = 'case_id' THEN
        affected_case := NEW.case_id;
    ELSIF TG_ARGV[1] = 'candidate_id' THEN
        SELECT c.case_id INTO affected_case FROM tooling_impactcandidate c WHERE c.id=NEW.candidate_id;
    ELSE
        SELECT c.case_id INTO affected_case
        FROM tooling_impactfollowup f JOIN tooling_impactcandidate c ON f.candidate_id=c.id
        WHERE f.id=NEW.follow_up_id;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM tooling_tooldelegation grant_record
        JOIN tooling_toolimpactcase c ON c.id=affected_case
        JOIN tooling_calibrationorder o ON o.id=c.order_id
        JOIN tooling_tooldelegation episode ON episode.id=o.delegation_id
        WHERE grant_record.id=NEW.delegation_id AND grant_record.action=TG_ARGV[0]
        AND grant_record.approval_id=episode.approval_id
        AND lower(grant_record.site)=lower(episode.site)
        AND NEW.signed_on BETWEEN grant_record.starts_on AND grant_record.ends_on
        AND grant_record.approval_reference =
            organisations_approval_reference_on(grant_record.approval_id, NEW.signed_on)
        AND EXISTS (
            SELECT 1 FROM people_person WHERE id=grant_record.person_id
              AND user_id=NULLIF(current_setting('airworthiness.user', true), '')::uuid
              AND (joined_on IS NULL OR joined_on <= NEW.signed_on)
              AND (left_on IS NULL OR left_on > NEW.signed_on)
        )
        AND NOT EXISTS (
            SELECT 1 FROM tooling_tooldelegationwithdrawal w WHERE w.delegation_id=grant_record.id
        )
    ) THEN
        RAISE check_violation USING MESSAGE='Affected-work evidence needs scoped delegated authority';
    END IF;
    RETURN NEW;
END;
$$;
"""

REVERSE = """
DROP FUNCTION tooling_check_impact_signer();
DROP FUNCTION tooling_check_impact_source();
"""


class Migration(migrations.Migration):
    dependencies = [("tooling", "0007_affected_work_records")]

    operations = [
        *[
            migrations.RunSQL(
                *protect_record_table(table, privileges=("SELECT", "INSERT"), parents=parents)
            )
            for table, parents in TABLES.items()
        ],
        *[
            migrations.RunSQL(
                f"CREATE TRIGGER history_refuse_update BEFORE UPDATE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION history_refuse();",
                f"DROP TRIGGER history_refuse_update ON {table};",
            )
            for table in TABLES
        ],
        migrations.RunSQL(FORWARD, REVERSE),
        *[
            migrations.RunSQL(
                f"CREATE TRIGGER tooling_impact_source BEFORE INSERT ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION tooling_check_impact_source();",
                f"DROP TRIGGER tooling_impact_source ON {table};",
            )
            for table in ("tooling_impactcandidate", "tooling_impacttransition")
        ],
        *[
            migrations.RunSQL(
                f"CREATE TRIGGER tooling_impact_signer BEFORE INSERT ON {table} "
                f"FOR EACH ROW EXECUTE FUNCTION tooling_check_impact_signer('{action}', '{key}');",
                f"DROP TRIGGER tooling_impact_signer ON {table};",
            )
            for table, (action, key) in SIGNED.items()
        ],
    ]
