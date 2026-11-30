"""Database rules for the licence route records (REQ-712, REQ-714, REQ-716).

What was signed on paper is recorded once and never altered, whoever asks:

- an examination attempt, once its result is recorded;
- an employment period, once the employer's confirmation is recorded, except
  that the day a continuing period ended may be given;
- a logbook entry, at any time, except that its countersignature may be
  given once;
- a type course, once its certificate of recognition is recorded;
- a type examination and a final assessment, ever;
- an on the job training task, as a logbook entry;
- a programme, except that a mentor recommendation may be given or, after a
  failed assessment, given again on a later day;
- a designation, except that the day it ended may be given once.

The trigger compares the row as JSON with the columns that may change taken
out, so a column added later is held by the rule as well.
"""

CREATE_RULES = """
CREATE FUNCTION licensing_attempt_result_kept() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF (OLD.multi_choice_mark IS NOT NULL OR OLD.essay_mark IS NOT NULL)
       AND to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD) THEN
        RAISE EXCEPTION 'An examination result, once recorded, is not changed'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER licensing_attempt_result_kept BEFORE UPDATE ON licensing_examinationattempt
    FOR EACH ROW EXECUTE FUNCTION licensing_attempt_result_kept();

CREATE FUNCTION licensing_employment_confirmation_kept() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.confirmed_on IS NOT NULL AND (
        (to_jsonb(NEW) - 'last_day') IS DISTINCT FROM (to_jsonb(OLD) - 'last_day')
        OR (OLD.last_day IS NOT NULL AND NEW.last_day IS DISTINCT FROM OLD.last_day)
    ) THEN
        RAISE EXCEPTION 'A confirmed employment period is not changed, except its last day'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER licensing_employment_confirmation_kept BEFORE UPDATE ON licensing_employmentperiod
    FOR EACH ROW EXECUTE FUNCTION licensing_employment_confirmation_kept();

CREATE FUNCTION licensing_entry_kept() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF (to_jsonb(NEW) - 'countersigned_on') IS DISTINCT FROM (to_jsonb(OLD) - 'countersigned_on')
       OR (OLD.countersigned_on IS NOT NULL
           AND NEW.countersigned_on IS DISTINCT FROM OLD.countersigned_on) THEN
        RAISE EXCEPTION 'A logbook entry is not changed, except to record its countersignature once'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER licensing_entry_kept BEFORE UPDATE ON licensing_experienceentry
    FOR EACH ROW EXECUTE FUNCTION licensing_entry_kept();
"""

CREATE_TRAINING_RULES = """
CREATE FUNCTION licensing_never_changed() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD) THEN
        RAISE EXCEPTION '% is recorded once and not changed', TG_TABLE_NAME
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER licensing_never_changed BEFORE UPDATE ON licensing_typeexamination
    FOR EACH ROW EXECUTE FUNCTION licensing_never_changed();
CREATE TRIGGER licensing_never_changed BEFORE UPDATE ON licensing_finalassessment
    FOR EACH ROW EXECUTE FUNCTION licensing_never_changed();

CREATE FUNCTION licensing_course_certificate_kept() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.certificate_on IS NOT NULL AND to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD) THEN
        RAISE EXCEPTION 'A type course with its certificate is not changed'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER licensing_course_certificate_kept BEFORE UPDATE ON licensing_typecourse
    FOR EACH ROW EXECUTE FUNCTION licensing_course_certificate_kept();

CREATE TRIGGER licensing_entry_kept BEFORE UPDATE ON licensing_taskrecord
    FOR EACH ROW EXECUTE FUNCTION licensing_entry_kept();

CREATE FUNCTION licensing_programme_kept() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF (to_jsonb(NEW) - 'recommended_on') IS DISTINCT FROM (to_jsonb(OLD) - 'recommended_on')
       OR NEW.recommended_on IS NULL AND OLD.recommended_on IS NOT NULL
       OR NEW.recommended_on < OLD.recommended_on THEN
        RAISE EXCEPTION 'A programme is not changed, except to record a mentor recommendation'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER licensing_programme_kept BEFORE UPDATE ON licensing_taskprogramme
    FOR EACH ROW EXECUTE FUNCTION licensing_programme_kept();

CREATE FUNCTION licensing_designation_kept() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF (to_jsonb(NEW) - 'ended_on') IS DISTINCT FROM (to_jsonb(OLD) - 'ended_on')
       OR (OLD.ended_on IS NOT NULL AND NEW.ended_on IS DISTINCT FROM OLD.ended_on) THEN
        RAISE EXCEPTION 'A designation is not changed, except to record the day it ended'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER licensing_designation_kept BEFORE UPDATE ON licensing_trainingdesignation
    FOR EACH ROW EXECUTE FUNCTION licensing_designation_kept();
"""

DROP_TRAINING_RULES = """
DROP TRIGGER licensing_designation_kept ON licensing_trainingdesignation;
DROP FUNCTION licensing_designation_kept();
DROP TRIGGER licensing_programme_kept ON licensing_taskprogramme;
DROP FUNCTION licensing_programme_kept();
DROP TRIGGER licensing_entry_kept ON licensing_taskrecord;
DROP TRIGGER licensing_course_certificate_kept ON licensing_typecourse;
DROP FUNCTION licensing_course_certificate_kept();
DROP TRIGGER licensing_never_changed ON licensing_finalassessment;
DROP TRIGGER licensing_never_changed ON licensing_typeexamination;
DROP FUNCTION licensing_never_changed();
"""

DROP_RULES = """
DROP TRIGGER licensing_entry_kept ON licensing_experienceentry;
DROP FUNCTION licensing_entry_kept();
DROP TRIGGER licensing_employment_confirmation_kept ON licensing_employmentperiod;
DROP FUNCTION licensing_employment_confirmation_kept();
DROP TRIGGER licensing_attempt_result_kept ON licensing_examinationattempt;
DROP FUNCTION licensing_attempt_result_kept();
"""
