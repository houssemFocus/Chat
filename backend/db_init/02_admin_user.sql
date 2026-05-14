-- Create ChatFocusAdmin user as the primary local admin
-- Username: ChatFocusAdmin
-- Password: Ch@tF0cus_Adm!n#2026!
-- This user is INDEPENDENT from AD authentication and authenticates directly against PostgreSQL
-- This admin has full access to LLM configuration settings

-- Create ChatFocusAdmin admin user (independent from AD)
DO $$
DECLARE
    admin_exists INTEGER;
BEGIN
    SELECT COUNT(*) INTO admin_exists FROM users WHERE username = 'ChatFocusAdmin';

    IF admin_exists = 0 THEN
        -- Password hash for "Ch@tF0cus_Adm!n#2026!" using SHA-256 with salt
        -- ChatFocusAdmin is the PRIMARY ADMIN user with full access to:
        -- - Inference backend selection (Ollama/vLLM)
        -- - Model selection for all users
        -- - Temperature settings
        -- - Token usage monitoring
        -- - User management
        -- This user authenticates locally via PostgreSQL, NOT via AD/OIDC
        INSERT INTO users (username, password_hash, email, is_admin, last_login)
        VALUES (
            'ChatFocusAdmin',
            'f0ac838bd370ce092bfc442300cc7128$325608cdbfe9ab57f3ad69e619adbe87626675dc8c66d92b78c00e853b2f34d5',
            'admin@chatfocus.local',
            TRUE,
            CURRENT_TIMESTAMP
        );

        RAISE NOTICE 'ChatFocusAdmin admin user created successfully (local auth, independent from AD)';
    ELSE
        -- Ensure existing ChatFocusAdmin user is admin and has correct password
        UPDATE users
        SET is_admin = TRUE,
            password_hash = 'f0ac838bd370ce092bfc442300cc7128$325608cdbfe9ab57f3ad69e619adbe87626675dc8c66d92b78c00e853b2f34d5'
        WHERE username = 'ChatFocusAdmin';
        RAISE NOTICE 'ChatFocusAdmin user verified as admin with updated password';
    END IF;
END $$;
