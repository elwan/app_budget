-- Priorité des projets : badge visible haute / moyenne / faible.
-- La colonne priority (INT, jamais utilisée) devient un texte contrôlé.
-- Valeurs actuelles toutes NULL : conversion sans perte. À appliquer
-- après 01–07, sur base jetable d'abord.
ALTER TABLE projects ALTER COLUMN priority DROP DEFAULT;
ALTER TABLE projects ALTER COLUMN priority TYPE TEXT USING priority::text;
ALTER TABLE projects ALTER COLUMN priority DROP DEFAULT;
ALTER TABLE projects ADD CONSTRAINT projects_priority_check
    CHECK (priority IS NULL OR priority IN ('haute', 'moyenne', 'faible'));
