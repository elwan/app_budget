-- Moyens de paiement : détails supplémentaires gérés dans les Réglages
-- (banque, numéro de compte, numéro de carte). Les numéros sont
-- stockés tels que saisis mais masqués à l'affichage (derniers
-- chiffres uniquement). À appliquer après 01–09, sur base jetable
-- d'abord. Aucune donnée réelle dans ce lot.
ALTER TABLE payment_methods ADD COLUMN IF NOT EXISTS bank_name TEXT;
ALTER TABLE payment_methods ADD COLUMN IF NOT EXISTS account_number TEXT;
ALTER TABLE payment_methods ADD COLUMN IF NOT EXISTS card_number TEXT;

-- Nouveaux moyens de paiement demandés (les existants sont conservés).
INSERT INTO payment_methods (name) VALUES
    ('Wave'), ('Orange Money'), ('MTN Money'), ('Autres')
ON CONFLICT (name) DO NOTHING;
