-- Dépenses autonomes, reformulation des achats mensuels et factures :
-- ni project_id, ni transaction_id. Type (fixe / occasionnelle /
-- courante) et catégorisation (8 catégories, sous-catégories validées
-- par le noyau expenses.py). À appliquer après 01–06, sur base jetable
-- d'abord ; aucune donnée réelle dans ce lot.
CREATE TABLE IF NOT EXISTS expenses (
    id SERIAL PRIMARY KEY,
    label TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('fixe', 'occasionnelle', 'courante')),
    category TEXT NOT NULL CHECK (category IN (
        'Logement et charges', 'Alimentation', 'Transport', 'Santé',
        'Habillement et soins', 'Éducation et famille',
        'Loisirs, culture et abonnements',
        'Dettes, frais bancaires et épargne')),
    subcategory TEXT NOT NULL,
    store TEXT NOT NULL DEFAULT '',
    expense_date DATE NOT NULL,
    quantity NUMERIC(18,4) CHECK (quantity IS NULL OR quantity > 0),
    unit TEXT,
    amount_xof NUMERIC(18,2) NOT NULL CHECK (amount_xof > 0),
    payment_kind TEXT NOT NULL DEFAULT 'card'
        CHECK (payment_kind IN ('cash', 'card', 'mobile_money')),
    period TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS expenses_date_idx ON expenses (expense_date);
CREATE INDEX IF NOT EXISTS expenses_kind_category_idx
    ON expenses (kind, category);
