-- migrate:up
COMMENT ON TABLE chat_app.conversations IS 'One owner per conversation; owner may invite organization members through conversation_participants. Pin/archive/folder are per user in conversation_user_state; the pinned_at/archived_at/folder_id columns here are no longer read or written by the application and are kept only to reverse the migration. current_turn_id is saved branch tip, not a live execution ID.';

-- migrate:down
COMMENT ON TABLE chat_app.conversations IS 'One owner per conversation; owner may invite organization members through conversation_participants. Pin/archive/folder are per user in conversation_user_state; the legacy columns here are kept until the cutover. current_turn_id is saved branch tip, not a live execution ID.';
