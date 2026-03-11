-- Create AdminChatABT user as the primary local admin
-- Username: AdminChatABT
-- Password: Ch@tABT_Adm1n#2026!Secure
-- This user is INDEPENDENT from AD authentication and authenticates directly against PostgreSQL
-- This admin has full access to LLM configuration settings

-- Create AdminChatABT admin user (independent from AD)
DO $$
DECLARE
    admin_exists INTEGER;
BEGIN
    SELECT COUNT(*) INTO admin_exists FROM users WHERE username = 'AdminChatABT';

    IF admin_exists = 0 THEN
        -- Password hash for "Ch@tABT_Adm1n#2026!Secure" using SHA-256 with salt
        -- AdminChatABT is the PRIMARY ADMIN user with full access to:
        -- - Inference backend selection (Ollama/LLMVerse)
        -- - Model selection for all users
        -- - Temperature settings
        -- - Token usage monitoring
        -- - User management
        -- This user authenticates locally via PostgreSQL, NOT via AD/OIDC
        INSERT INTO users (username, password_hash, email, is_admin, last_login)
        VALUES (
            'AdminChatABT',
            'f7e8d9c0b1a2345678901234567890ab$6e42fea7c4e5ac9ae46d79596f24cbfd2730e2d90a66e11fca61389d847a8cef',
            'admin@chatabt.local',
            TRUE,
            CURRENT_TIMESTAMP
        );

        RAISE NOTICE 'AdminChatABT admin user created successfully (local auth, independent from AD)';
    ELSE
        -- Ensure existing AdminChatABT user is admin and has correct password
        UPDATE users
        SET is_admin = TRUE,
            password_hash = 'f7e8d9c0b1a2345678901234567890ab$6e42fea7c4e5ac9ae46d79596f24cbfd2730e2d90a66e11fca61389d847a8cef'
        WHERE username = 'AdminChatABT';
        RAISE NOTICE 'AdminChatABT user verified as admin with updated password';
    END IF;
END $$;

