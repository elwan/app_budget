-- Rattachement des moyens de paiement et des contreparties aux
-- dépenses autonomes (migration 07). Sans projet ni transaction :
-- seul le lien vers le référentiel payment_methods / payees.
-- À appliquer après 01–11, sur base jetable d'abord.
ALTER TABLE expenses ADD COLUMN IF NOT EXISTS payment_method_id INT REFERENCES payment_methods(id);
ALTER TABLE expenses ADD COLUMN IF NOT EXISTS payee_id INT REFERENCES payees(id);
