-- Budget App Schema PostgreSQL ACID
CREATE TABLE currencies (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE exchange_rates (
    id SERIAL PRIMARY KEY,
    currency_from TEXT NOT NULL REFERENCES currencies(code),
    currency_to TEXT NOT NULL REFERENCES currencies(code),
    rate NUMERIC(18,6) NOT NULL CHECK (rate > 0),
    date DATE NOT NULL,
    UNIQUE(currency_from, currency_to, date)
);

CREATE TABLE payment_methods (
    id SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE payees (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    iban TEXT,
    swift TEXT,
    mobile_money TEXT
);

CREATE TABLE projects (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT,
    budget_initial_xof NUMERIC(18,2) DEFAULT 0,
    advance_xof NUMERIC(18,2) DEFAULT 0,
    remaining_xof NUMERIC(18,2) GENERATED ALWAYS AS (budget_initial_xof - advance_xof) STORED,
    status TEXT,
    priority INT,
    is_active BOOLEAN DEFAULT TRUE,
    details TEXT,
    UNIQUE(name)
);

CREATE TABLE project_members (
    id SERIAL PRIMARY KEY,
    project_id INT REFERENCES projects(id) ON DELETE CASCADE,
    user_id INT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('owner','editor','viewer'))
);

CREATE TABLE transactions (
    id SERIAL PRIMARY KEY,
    project_id INT REFERENCES projects(id),
    description TEXT,
    amount_original NUMERIC(18,2) NOT NULL,
    currency_original TEXT NOT NULL REFERENCES currencies(code),
    amount_xof NUMERIC(18,2) NOT NULL,
    exchange_rate_used NUMERIC(18,6),
    payment_method_id INT REFERENCES payment_methods(id),
    payee_id INT REFERENCES payees(id),
    transaction_date DATE,
    is_active BOOLEAN DEFAULT TRUE,
    note TEXT,
    CHECK (amount_xof >= 0)
);

CREATE TABLE payment_schedules (
    id SERIAL PRIMARY KEY,
    project_id INT REFERENCES projects(id),
    due_date DATE NOT NULL,
    amount_xof NUMERIC(18,2) NOT NULL,
    paid_at DATE,
    payment_method_id INT REFERENCES payment_methods(id)
);

CREATE TABLE documents (
    id SERIAL PRIMARY KEY,
    transaction_id INT REFERENCES transactions(id),
    file_url TEXT NOT NULL,
    mime_type TEXT
);

CREATE TABLE audit_log (
    id SERIAL PRIMARY KEY,
    table_name TEXT NOT NULL,
    record_id INT NOT NULL,
    action TEXT NOT NULL,
    changed_by INT,
    changed_at TIMESTAMPTZ DEFAULT NOW()
);

-- Seed
INSERT INTO currencies(code,name) VALUES ('XOF','Franc CFA'),('USD','Dollar US'),('EUR','Euro');
INSERT INTO payment_methods(name) VALUES ('Virement'),('Espèces'),('Mobile Money');
INSERT INTO payees(name,iban,swift) VALUES ('SOCIETE CIVILE IMMOBILIERE KIMIA','SN21 3010 0100 3365 4241 0179','CORISNDA');
