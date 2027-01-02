-- Règles métier convenues (NON appliquée en production dans ce lot).
-- Avances : une avance est une transaction ; les détails liés la découpent.
ALTER TABLE users ADD COLUMN IF NOT EXISTS is_admin BOOLEAN DEFAULT FALSE;

ALTER TABLE projects ADD COLUMN IF NOT EXISTS overrun_threshold_pct NUMERIC(5,2);
ALTER TABLE projects ADD COLUMN IF NOT EXISTS created_by INT REFERENCES users(id);
ALTER TABLE projects ADD COLUMN IF NOT EXISTS created_by_admin BOOLEAN DEFAULT FALSE;
ALTER TABLE projects ADD COLUMN IF NOT EXISTS archived_batch TEXT;

ALTER TABLE transactions ADD COLUMN IF NOT EXISTS is_advance BOOLEAN DEFAULT FALSE;
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS advance_id INT REFERENCES transactions(id) ON DELETE SET NULL;
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS exchange_rate_used NUMERIC(18,6);
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS former_project_id INT REFERENCES projects(id);

-- Réglages globaux (ex. overrun_threshold_pct, valeur par défaut 10).
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
INSERT INTO app_settings(key, value) VALUES ('overrun_threshold_pct', '10')
ON CONFLICT (key) DO NOTHING;

CREATE TABLE IF NOT EXISTS approvals (
    id SERIAL PRIMARY KEY,
    project_id INT REFERENCES projects(id),
    transaction_id INT REFERENCES transactions(id),
    amount_xof NUMERIC(18,2),
    requested_by INT REFERENCES users(id),
    approved_by INT REFERENCES users(id),
    approver_role TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    operation_fingerprint TEXT,
    used_at TIMESTAMPTZ,
    approved_at TIMESTAMPTZ,
    reason TEXT
);
-- Une decision approuvee et non utilisee ne peut couvrir qu'une operation.
CREATE UNIQUE INDEX IF NOT EXISTS approvals_fingerprint_active_idx
    ON approvals (project_id, operation_fingerprint)
    WHERE status = 'approved' AND used_at IS NULL AND operation_fingerprint IS NOT NULL;
