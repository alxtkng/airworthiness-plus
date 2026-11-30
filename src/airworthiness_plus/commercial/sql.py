"""Database rules for the commercial records (REQ-622, REQ-624).

An enquiry is kept as it was received. When it is from a customer, the
database writes the customer's name as it stood, and when it names an
aircraft of the records, the aircraft's registration as it stood, whatever
the application sends. Nothing it says is altered afterwards; the reply and
the outcome are each recorded once.
"""

CREATE_ENQUIRY_RULES = """
CREATE FUNCTION commercial_enquiry_rules() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.customer_id IS NOT NULL THEN
            SELECT name INTO NEW.name FROM customers_customer WHERE id = NEW.customer_id;
        END IF;
        IF NEW.aircraft_id IS NOT NULL THEN
            SELECT registration INTO NEW.registration
              FROM aircraft_aircraft WHERE id = NEW.aircraft_id;
        END IF;
        NEW.name := COALESCE(NEW.name, '');
        NEW.registration := COALESCE(NEW.registration, '');
        RETURN NEW;
    END IF;

    IF NEW.year IS DISTINCT FROM OLD.year
       OR NEW.number IS DISTINCT FROM OLD.number
       OR NEW.customer_id IS DISTINCT FROM OLD.customer_id
       OR NEW.name IS DISTINCT FROM OLD.name
       OR NEW.aircraft_id IS DISTINCT FROM OLD.aircraft_id
       OR NEW.registration IS DISTINCT FROM OLD.registration
       OR NEW.asked_for IS DISTINCT FROM OLD.asked_for
       OR NEW.detail IS DISTINCT FROM OLD.detail
       OR NEW.received_on IS DISTINCT FROM OLD.received_on
       OR NEW.source IS DISTINCT FROM OLD.source
       OR NEW.reply_by IS DISTINCT FROM OLD.reply_by THEN
        RAISE EXCEPTION 'What an enquiry says is never altered once recorded'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.replied_on IS NOT NULL AND NEW.replied_on IS DISTINCT FROM OLD.replied_on THEN
        RAISE EXCEPTION 'The reply to an enquiry is recorded once'
            USING ERRCODE = 'check_violation';
    END IF;
    IF OLD.closed_on IS NOT NULL THEN
        RAISE EXCEPTION 'An enquiry is closed once' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER enquiry_rules BEFORE INSERT OR UPDATE ON commercial_enquiry
    FOR EACH ROW EXECUTE FUNCTION commercial_enquiry_rules();
"""

DROP_ENQUIRY_RULES = """
DROP TRIGGER enquiry_rules ON commercial_enquiry;
DROP FUNCTION commercial_enquiry_rules();
"""
