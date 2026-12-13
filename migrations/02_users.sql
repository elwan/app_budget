-- Users table for registration and RBAC
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Seed test user for E2E
INSERT INTO users(email, password_hash, full_name) VALUES (
    'test@example.com',
    '$pbkdf2-sha256$29000$.h.j1JoTgnCOEcK4t9aaEw$61XcjIvNuu5gotKMtNmSgJA86OIwqgmdsVxlXojfGs8',
    'Test User'
) ON CONFLICT DO NOTHING;

-- Ensure project_members for test user
INSERT INTO project_members(project_id,user_id,role) 
SELECT p.id, u.id, 'owner' FROM projects p, users u WHERE u.email='test@example.com' AND NOT EXISTS (SELECT 1 FROM project_members pm WHERE pm.user_id=u.id AND pm.project_id=p.id) LIMIT 1;

-- Ensure project_members references users
ALTER TABLE project_members
    ADD CONSTRAINT project_members_user_fk FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
