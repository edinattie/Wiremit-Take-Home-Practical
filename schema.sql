-- Wiremit transfers service: database schema

DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS recipients;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    id          BIGSERIAL    PRIMARY KEY,
    full_name   VARCHAR(120) NOT NULL CHECK (btrim(full_name) <> ''),
    email       VARCHAR(254) NOT NULL UNIQUE CHECK (email = lower(email)),
    password_hash TEXT       NOT NULL,           -- PBKDF2-SHA256, never the plain password
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE recipients (
    id           BIGSERIAL    PRIMARY KEY,
    customer_id  BIGINT       NOT NULL REFERENCES customers (id) ON DELETE CASCADE,
    full_name    VARCHAR(120) NOT NULL CHECK (btrim(full_name) <> ''),
    country      CHAR(2)      NOT NULL,          -- ISO 3166-1 alpha-2, e.g. ZW
    account_ref  VARCHAR(64)  NOT NULL,          -- wallet number / bank account reference
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    -- Lets transfers prove that a recipient belongs to the same customer.
    UNIQUE (id, customer_id)
);

CREATE TABLE transfers (
    id           BIGSERIAL     PRIMARY KEY,
    customer_id  BIGINT        NOT NULL,
    recipient_id BIGINT        NOT NULL,
    amount       NUMERIC(12,2) NOT NULL CHECK (amount BETWEEN 10.00 AND 1000.00),
    fee          NUMERIC(12,2) NOT NULL CHECK (fee >= 2.00),
    total        NUMERIC(12,2) NOT NULL,
    status       VARCHAR(10)   NOT NULL DEFAULT 'PENDING'
                 CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CHECK (total = amount + fee),
    FOREIGN KEY (customer_id)  REFERENCES customers (id),
    -- Composite key: the recipient must belong to this same customer.
    FOREIGN KEY (recipient_id, customer_id) REFERENCES recipients (id, customer_id)
);

CREATE INDEX idx_transfers_customer_created ON transfers (customer_id, created_at DESC);
CREATE INDEX idx_transfers_pending ON transfers (created_at) WHERE status = 'PENDING';
CREATE INDEX idx_recipients_customer ON recipients (customer_id);
