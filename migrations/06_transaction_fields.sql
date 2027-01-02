-- Champs de transaction utilisés par les endpoints (création, liste,
-- modification, exports) mais absents de la table créée par 01_schema.sql.
-- Sans eux, POST /transactions échoue (UndefinedColumn) et la liste des
-- transactions aussi. À appliquer après 04/05, sur base jetable d'abord.
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS tags TEXT[];
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS transaction_type TEXT NOT NULL DEFAULT 'simple';
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS recurrence_frequency TEXT;
