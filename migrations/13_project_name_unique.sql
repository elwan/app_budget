-- Unicité des noms de projets (insensible à la casse) et cohérence
-- des dates : la date de fin, quand elle existe, doit être strictement
-- supérieure à la date de début. À appliquer après 01–12, sur base
-- jetable d'abord. L'unicité applicative renvoie 409 ; l'index est
-- la garantie de dernier recours.
CREATE UNIQUE INDEX IF NOT EXISTS projects_name_lower_unique_idx
    ON projects (lower(name));
ALTER TABLE projects ADD CONSTRAINT projects_dates_coherent_check
    CHECK (start_date IS NULL OR end_date IS NULL OR end_date > start_date);
