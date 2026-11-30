"""Prevent changes to issued invoices and serialise receipt limits at the database."""

CREATE = """
CREATE FUNCTION commercial_invoice_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT name INTO NEW.customer_name FROM customers_customer WHERE id=NEW.customer_id;
        SELECT registration INTO NEW.registration FROM aircraft_aircraft WHERE id=NEW.aircraft_id;
        NEW.registration := coalesce(NEW.registration, '');
        IF NEW.sealed OR NEW.voided_on IS NOT NULL THEN
            RAISE EXCEPTION 'An invoice starts before its lines are sealed' USING ERRCODE='23514';
        END IF;
    ELSE
        IF (to_jsonb(OLD) - ARRAY['sealed','voided_on','void_reason']) <>
           (to_jsonb(NEW) - ARRAY['sealed','voided_on','void_reason'])
           OR OLD.voided_on IS NOT NULL THEN
            RAISE EXCEPTION 'An invoice keeps its issued values' USING ERRCODE='23514';
        END IF;
        IF NOT OLD.sealed THEN
            IF NOT NEW.sealed OR NEW.voided_on IS NOT NULL OR NOT EXISTS
                (SELECT 1 FROM commercial_invoiceline WHERE invoice_id=NEW.id)
                OR (NEW.kind='Released Work') <> EXISTS
                    (SELECT 1 FROM commercial_invoicedrelease WHERE invoice_id=NEW.id) THEN
                RAISE EXCEPTION 'An invoice needs its lines and source' USING ERRCODE='23514';
            END IF;
        ELSIF NOT NEW.sealed OR NEW.voided_on IS NULL OR EXISTS (
            SELECT 1 FROM commercial_payment WHERE invoice_id=NEW.id
               AND (withdrawn_on IS NULL OR withdrawn_on > NEW.voided_on)) THEN
            RAISE EXCEPTION 'Only an invoice with no receipts can be voided'
                USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER invoice_guard BEFORE INSERT OR UPDATE ON commercial_invoice
    FOR EACH ROW EXECUTE FUNCTION commercial_invoice_guard();

CREATE FUNCTION commercial_invoice_evidence_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE issued boolean;
BEGIN
    SELECT sealed INTO issued FROM commercial_invoice WHERE id=NEW.invoice_id FOR UPDATE;
    IF TG_OP='UPDATE' OR issued THEN
        RAISE EXCEPTION 'Issued invoice evidence cannot change' USING ERRCODE='23514';
    END IF;
    IF TG_TABLE_NAME='commercial_invoicedrelease' THEN
        PERFORM 1 FROM organisations_organisation WHERE id=NEW.organisation_id FOR UPDATE;
        IF EXISTS (SELECT 1 FROM commercial_invoicedrelease r
                   JOIN commercial_invoice i ON i.id=r.invoice_id
                   WHERE r.release_id=NEW.release_id AND i.voided_on IS NULL) THEN
            RAISE EXCEPTION 'This certificate is already invoiced' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER invoiceline_guard BEFORE INSERT OR UPDATE ON commercial_invoiceline
    FOR EACH ROW EXECUTE FUNCTION commercial_invoice_evidence_guard();
CREATE TRIGGER invoicedrelease_guard BEFORE INSERT OR UPDATE ON commercial_invoicedrelease
    FOR EACH ROW EXECUTE FUNCTION commercial_invoice_evidence_guard();
CREATE FUNCTION commercial_payment_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE inv commercial_invoice; net bigint; paid bigint;
BEGIN
    SELECT * INTO inv FROM commercial_invoice WHERE id=NEW.invoice_id FOR UPDATE;
    IF NOT inv.sealed OR inv.voided_on IS NOT NULL OR NEW.received_on < inv.raised_on THEN
        RAISE EXCEPTION 'The invoice cannot receive a payment' USING ERRCODE='23514';
    END IF;
    IF TG_OP='INSERT' THEN
        SELECT coalesce(sum(amount),0) INTO net FROM commercial_invoiceline WHERE invoice_id=inv.id;
        SELECT coalesce(sum(amount),0) INTO paid FROM commercial_payment
         WHERE invoice_id=inv.id AND withdrawn_on IS NULL;
        IF NEW.withdrawn_on IS NOT NULL OR
           NEW.amount > net + (net * inv.value_added_tax_rate / 10000) - paid THEN
            RAISE EXCEPTION 'The payment exceeds the invoice balance' USING ERRCODE='23514';
        END IF;
    ELSIF OLD.withdrawn_on IS NOT NULL OR NEW.withdrawn_on IS NULL OR
        (to_jsonb(OLD) - ARRAY['withdrawn_on','withdrawal_reason']) <>
        (to_jsonb(NEW) - ARRAY['withdrawn_on','withdrawal_reason']) THEN
        RAISE EXCEPTION 'A payment can only be withdrawn once' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER payment_guard BEFORE INSERT OR UPDATE ON commercial_payment
    FOR EACH ROW EXECUTE FUNCTION commercial_payment_guard();
"""
DROP = """
DROP TRIGGER payment_guard ON commercial_payment;
DROP TRIGGER invoicedrelease_guard ON commercial_invoicedrelease;
DROP TRIGGER invoiceline_guard ON commercial_invoiceline;
DROP TRIGGER invoice_guard ON commercial_invoice;
DROP FUNCTION commercial_payment_guard(), commercial_invoice_evidence_guard(),
              commercial_invoice_guard();
"""
