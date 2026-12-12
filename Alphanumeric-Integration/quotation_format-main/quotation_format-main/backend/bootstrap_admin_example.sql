-- Run only after confirming the actual Clerk account is the authorized initial administrator.
-- In pgAdmin Query Tool connected to alphanumeric_project_management:
-- Replace placeholders, then run ONCE. Never share Clerk API keys/passwords.
INSERT INTO public.users (clerk_user_id, email, full_name, role, is_active, created_at)
VALUES ('user_REPLACE_WITH_REAL_ID', 'admin@example.com', 'Administrator', 'admin', TRUE, NOW())
ON CONFLICT (clerk_user_id) DO NOTHING;
