-- Migration: Add is_draft column to mini_verses table
-- This column tracks Mini Verses that are still being created in the wizard
-- and should not appear in the sidebar until the user clicks "Finish"

-- Add is_draft column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'mini_verses' AND column_name = 'is_draft'
    ) THEN
        ALTER TABLE mini_verses ADD COLUMN is_draft BOOLEAN DEFAULT FALSE;
        RAISE NOTICE 'Added is_draft column to mini_verses table';
    ELSE
        RAISE NOTICE 'is_draft column already exists in mini_verses table';
    END IF;
END $$;

