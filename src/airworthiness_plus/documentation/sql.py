"""Database rules for controlled documents and revisions (REQ-540, REQ-542).

A document's type never changes, so an exposition stays the exposition. A
revision moves from Draft to In Review and back, and from either to Issued
or Withdrawn, and never out of those two. Once issued or withdrawn nothing
of it changes, except that the day its amendment was sent to the Civil
Aviation Authority is recorded once. The database refuses otherwise,
whatever the application sends.
"""

CREATE_DOCUMENT_RULES = """
CREATE FUNCTION documentation_document_rules() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.kind IS DISTINCT FROM OLD.kind THEN
        RAISE EXCEPTION 'The type of a controlled document is never changed'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER document_rules BEFORE UPDATE ON documentation_controlleddocument
    FOR EACH ROW EXECUTE FUNCTION documentation_document_rules();

CREATE FUNCTION documentation_revision_rules() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.document_id IS DISTINCT FROM OLD.document_id
       OR NEW.label IS DISTINCT FROM OLD.label
       OR NEW.route IS DISTINCT FROM OLD.route
       OR NEW.started_on IS DISTINCT FROM OLD.started_on THEN
        RAISE EXCEPTION 'The document, number, route and start of a revision are never changed'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.stage IN ('Issued', 'Withdrawn') THEN
        IF NEW.stage IS DISTINCT FROM OLD.stage
           OR NEW.changes IS DISTINCT FROM OLD.changes
           OR NEW.chapters IS DISTINCT FROM OLD.chapters
           OR NEW.issued_on IS DISTINCT FROM OLD.issued_on
           OR NEW.issued_by_id IS DISTINCT FROM OLD.issued_by_id
           OR NEW.withdrawn_on IS DISTINCT FROM OLD.withdrawn_on
           OR NEW.authority_approved_on IS DISTINCT FROM OLD.authority_approved_on
           OR (OLD.submitted_on IS NOT NULL
               AND NEW.submitted_on IS DISTINCT FROM OLD.submitted_on) THEN
            RAISE EXCEPTION 'An issued or withdrawn revision is never changed'
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    IF OLD.authority_approved_on IS NOT NULL
       AND NEW.authority_approved_on IS DISTINCT FROM OLD.authority_approved_on THEN
        RAISE EXCEPTION 'The approval of a revision is recorded once'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER revision_rules BEFORE UPDATE ON documentation_documentrevision
    FOR EACH ROW EXECUTE FUNCTION documentation_revision_rules();
"""

DROP_DOCUMENT_RULES = """
DROP TRIGGER revision_rules ON documentation_documentrevision;
DROP FUNCTION documentation_revision_rules();
DROP TRIGGER document_rules ON documentation_controlleddocument;
DROP FUNCTION documentation_document_rules();
"""
