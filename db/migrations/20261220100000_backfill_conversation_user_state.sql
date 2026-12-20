-- migrate:up
INSERT INTO chat_app.conversation_user_state (conversation_id, user_id, organization_id, pinned_at, archived_at, folder_id)
SELECT c.id, c.owner_user_id, w.organization_id, c.pinned_at, c.archived_at, c.folder_id
FROM chat_app.conversations c
JOIN chat_app.workspaces w ON w.id = c.workspace_id
WHERE c.deleted_at IS NULL
  AND (c.pinned_at IS NOT NULL OR c.archived_at IS NOT NULL OR c.folder_id IS NOT NULL)
  AND (w.organization_id IS NULL OR EXISTS (
        SELECT 1 FROM chat_app.organization_members m
        WHERE m.organization_id = w.organization_id AND m.user_id = c.owner_user_id AND m.is_active))
ON CONFLICT (conversation_id, user_id) DO NOTHING;

-- migrate:down
