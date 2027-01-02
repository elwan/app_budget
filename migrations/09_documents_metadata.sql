-- Métadonnées de documents pour visualisation / téléchargement /
-- remplacement / suppression : nom d'origine conservé (affichage et
-- téléchargement) et clé MinIO explicite (ne pas dépendre de l'URL
-- interne). À appliquer après 01–08, sur base jetable d'abord.
ALTER TABLE documents ADD COLUMN IF NOT EXISTS filename TEXT;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS storage_key TEXT;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();
-- Rétro-remplissage depuis l'URL interne (bucket documents).
UPDATE documents SET storage_key = split_part(file_url, '/documents/', 2)
WHERE storage_key IS NULL AND file_url LIKE '%/documents/%';
UPDATE documents SET filename = split_part(file_url, '/', array_length(string_to_array(file_url, '/'), 1))
WHERE filename IS NULL;
