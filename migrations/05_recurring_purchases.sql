-- Activités récurrentes : achats mensuels et factures. PRÉPARÉE, NON APPLIQUÉE.
-- À appliquer uniquement sur une base jetable après revue d'isolation.
-- Aucune donnée réelle, aucune migration sur production dans ce lot.

-- Justificatifs de projet (l'upload existant écrivait déjà project_id).
ALTER TABLE documents ADD COLUMN IF NOT EXISTS project_id INT REFERENCES projects(id);

-- Lignes d'achat : un justificatif/ticket se relie à UNE dépense existante
-- (transaction_id NOT NULL) ; la dépense elle-même reste créée/validée
-- par les endpoints transactions existants (règles budgétaires intactes).
-- Invariant : project_id de la ligne == project_id de la transaction,
-- garanti par clé étrangère composite (les FK séparées ne le suffiraient pas).
CREATE TABLE IF NOT EXISTS purchase_items (
    id SERIAL PRIMARY KEY,
    project_id INT NOT NULL REFERENCES projects(id),
    transaction_id INT NOT NULL REFERENCES transactions(id),
    store TEXT NOT NULL,
    purchase_date DATE NOT NULL,
    product_normalized TEXT NOT NULL,
    product_display TEXT NOT NULL,
    quantity NUMERIC(18,4) NOT NULL CHECK (quantity > 0),
    unit TEXT NOT NULL,
    price_xof NUMERIC(18,2) NOT NULL CHECK (price_xof > 0),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
ALTER TABLE transactions ADD CONSTRAINT transactions_id_project_key UNIQUE (id, project_id);
ALTER TABLE purchase_items ADD CONSTRAINT purchase_items_tx_project_fk
    FOREIGN KEY (transaction_id, project_id) REFERENCES transactions (id, project_id);
CREATE INDEX IF NOT EXISTS purchase_items_project_date_idx
    ON purchase_items (project_id, purchase_date);
CREATE INDEX IF NOT EXISTS purchase_items_product_idx
    ON purchase_items (project_id, product_normalized, unit, quantity);

-- Factures d'eau / d'électricité : moyen de paiement DÉCLARÉ uniquement
-- (cash / card / mobile_money), aucune coordonnée de carte, aucun statut
-- payé inféré du scan. Période jamais inférée.
CREATE TABLE IF NOT EXISTS bills (
    id SERIAL PRIMARY KEY,
    project_id INT NOT NULL REFERENCES projects(id),
    transaction_id INT NOT NULL REFERENCES transactions(id),
    bill_type TEXT NOT NULL CHECK (bill_type IN ('water', 'electricity')),
    bill_date DATE NOT NULL,
    amount_xof NUMERIC(18,2) NOT NULL CHECK (amount_xof > 0),
    payment_kind TEXT NOT NULL CHECK (payment_kind IN ('cash', 'card', 'mobile_money')),
    period TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
ALTER TABLE bills ADD CONSTRAINT bills_tx_project_fk
    FOREIGN KEY (transaction_id, project_id) REFERENCES transactions (id, project_id);
CREATE INDEX IF NOT EXISTS bills_project_date_idx ON bills (project_id, bill_date);
