-- Fields used by the projects API.
ALTER TABLE projects ADD COLUMN IF NOT EXISTS parent_id INTEGER;
ALTER TABLE projects ADD COLUMN IF NOT EXISTS budget_currency TEXT DEFAULT 'XOF';
ALTER TABLE projects ADD COLUMN IF NOT EXISTS advance_currency TEXT DEFAULT 'XOF';
