"""Database rules for the reading that was assigned and the identity that acknowledged it."""

RULES = """
CREATE FUNCTION documentation_reading_source() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.revision_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM documentation_documentrevision r
        JOIN documentation_controlleddocument d ON r.document_id=d.id
        WHERE r.id=NEW.revision_id AND r.stage='Issued'
        AND (NEW.part='' OR d.kind='Exposition')
        AND (NEW.audience<>'New Starter' OR d.kind='Exposition')
    ) THEN
        RAISE EXCEPTION 'Reading needs an issued revision and the applicable exposition part';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER reading_source BEFORE INSERT ON documentation_reading
    FOR EACH ROW EXECUTE FUNCTION documentation_reading_source();

CREATE FUNCTION documentation_own_acknowledgement() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='UPDATE' AND (OLD.acknowledged_at IS NOT NULL OR OLD.previous_evidence<>'' OR
        (to_jsonb(NEW) - ARRAY['acknowledged_at','acknowledged_by_id']) IS DISTINCT FROM
        (to_jsonb(OLD) - ARRAY['acknowledged_at','acknowledged_by_id'])
        OR NEW.acknowledged_by_id IS NULL)
    THEN RAISE EXCEPTION 'A reading recipient can only acknowledge once'; END IF;
    IF NEW.acknowledged_by_id IS NOT NULL THEN
        IF NEW.acknowledged_by_id IS DISTINCT FROM
            NULLIF(current_setting('airworthiness.user', true),'')::uuid
            OR NOT EXISTS (SELECT 1 FROM people_person p WHERE p.id=NEW.person_id
                           AND p.user_id=NEW.acknowledged_by_id AND p.left_on IS NULL)
        THEN RAISE EXCEPTION 'Only the named recipient acknowledges their own reading'; END IF;
        NEW.acknowledged_at := statement_timestamp();
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER own_acknowledgement BEFORE INSERT OR UPDATE ON documentation_readingrecipient
    FOR EACH ROW EXECUTE FUNCTION documentation_own_acknowledgement();
"""

REVERSE_RULES = """
DROP TRIGGER own_acknowledgement ON documentation_readingrecipient;
DROP FUNCTION documentation_own_acknowledgement();
DROP TRIGGER reading_source ON documentation_reading;
DROP FUNCTION documentation_reading_source();
"""
