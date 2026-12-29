-- Migration 003: quizzes, grading and mastery for courses added through the Course Library.
-- Contracts v1.2 (contracts/models.py). Needed only for an existing PostgreSQL database.
--
-- questions.topic and topic_mastery.topic now accept a course ID as well as the three taught
-- topics, using the same pattern ask_log.topic has used since migration 002. Existing rows keep
-- their values, so nothing has to be backfilled.
BEGIN;
ALTER TABLE questions DROP CONSTRAINT IF EXISTS questions_topic_check;
ALTER TABLE questions ADD CONSTRAINT questions_topic_check
  CHECK (topic ~ '^[a-z0-9][a-z0-9_-]{0,79}$');

ALTER TABLE topic_mastery DROP CONSTRAINT IF EXISTS topic_mastery_topic_check;
ALTER TABLE topic_mastery ADD CONSTRAINT topic_mastery_topic_check
  CHECK (topic ~ '^[a-z0-9][a-z0-9_-]{0,79}$');
COMMIT;
