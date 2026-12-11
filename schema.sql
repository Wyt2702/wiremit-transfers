-- Wiremit take-home: customers, their recipients, and transfers.

DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS recipients;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name  TEXT        NOT NULL,
    email      TEXT        NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE recipients (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT      NOT NULL REFERENCES customers (id),
    full_name   TEXT        NOT NULL,
    phone       TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Target for the composite foreign key in transfers (see transfers_recipient_fk).
    CONSTRAINT recipients_id_customer_key UNIQUE (id, customer_id)
);

CREATE TABLE transfers (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT        NOT NULL REFERENCES customers (id),
    recipient_id BIGINT        NOT NULL,
    amount       NUMERIC(12,2) NOT NULL,  -- USD
    fee          NUMERIC(12,2) NOT NULL,  -- USD
    total        NUMERIC(12,2) NOT NULL,  -- USD, what the customer pays
    status       TEXT          NOT NULL DEFAULT 'PENDING',
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT transfers_amount_check CHECK (amount BETWEEN 10 AND 1000),
    CONSTRAINT transfers_fee_check    CHECK (fee >= 2),
    CONSTRAINT transfers_total_check  CHECK (total = amount + fee),
    CONSTRAINT transfers_status_check
        CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    -- The recipient must belong to the customer who is sending.
    CONSTRAINT transfers_recipient_fk FOREIGN KEY (recipient_id, customer_id)
        REFERENCES recipients (id, customer_id)
);

-- Lookups of a customer's recipients. The UNIQUE (id, customer_id) index starts
-- with id, so it can't serve searches on customer_id alone.
CREATE INDEX recipients_customer_id_idx ON recipients (customer_id);

-- A customer's transfers newest first (GET /customers/{id}/transfers),
-- and the NOT EXISTS check in query (c).
CREATE INDEX transfers_customer_created_idx ON transfers (customer_id, created_at DESC);

-- Queries (a) and (b): filter on status, then range/sort on created_at.
CREATE INDEX transfers_status_created_idx ON transfers (status, created_at);
