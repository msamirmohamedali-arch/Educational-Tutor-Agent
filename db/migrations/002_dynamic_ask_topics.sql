-- Proposed optional migration for PostgreSQL, review with backend/database owners.
-- Required only when using PostgreSQL with newly uploaded chat course IDs.
-- Existing local MemoryStore integration does not need this migration.
BEGIN;
ALTER TABLE ask_log DROP CONSTRAINT IF EXISTS ask_log_topic_check;
ALTER TABLE ask_log ADD CONSTRAINT ask_log_topic_check
  CHECK (topic IS NULL OR topic ~ '^[a-z0-9][a-z0-9_-]{0,79}$');
COMMIT;
