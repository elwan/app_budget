-- Contreparties : identification complète (prénom, nom, société, type,
-- contact, compte). La colonne name historique reste la valeur
-- d'affichage de repli ; les numéros sont masqués à l'affichage.
-- À appliquer après 01–10, sur base jetable d'abord.
ALTER TABLE payees ADD COLUMN IF NOT EXISTS first_name TEXT;
ALTER TABLE payees ADD COLUMN IF NOT EXISTS last_name TEXT;
ALTER TABLE payees ADD COLUMN IF NOT EXISTS company TEXT;
ALTER TABLE payees ADD COLUMN IF NOT EXISTS type TEXT NOT NULL DEFAULT 'personne'
    CHECK (type IN ('personne', 'entreprise', 'organisme'));
ALTER TABLE payees ADD COLUMN IF NOT EXISTS phone TEXT;
ALTER TABLE payees ADD COLUMN IF NOT EXISTS email TEXT;
ALTER TABLE payees ADD COLUMN IF NOT EXISTS address TEXT;
ALTER TABLE payees ADD COLUMN IF NOT EXISTS account_number TEXT;
UPDATE payees SET first_name = name WHERE first_name IS NULL AND name IS NOT NULL;
