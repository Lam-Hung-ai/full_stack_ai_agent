-- migrate:up
-- A locked account (users.is_active = false) keeps its organization membership, so the
-- owner's pin/archive/folder state stays valid and survives the lock; only leaving the
-- organization revokes it. Participants' state still needs both accounts active.
CREATE OR REPLACE FUNCTION chat_app.guard_user_state_scope() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE c chat_app.conversations%ROWTYPE; org uuid;
BEGIN
    IF TG_OP = 'UPDATE' AND (NEW.conversation_id, NEW.user_id, NEW.organization_id)
        IS DISTINCT FROM (OLD.conversation_id, OLD.user_id, OLD.organization_id) THEN
        RAISE EXCEPTION 'User state identity is immutable';
    END IF;
    -- Clearing only the folder (the folder was deleted, ON DELETE SET NULL) is
    -- cleanup, not a grant: it must work even when the owner was deactivated.
    IF TG_OP = 'UPDATE' AND NEW.folder_id IS NULL AND OLD.folder_id IS NOT NULL
        AND (NEW.pinned_at, NEW.archived_at) IS NOT DISTINCT FROM (OLD.pinned_at, OLD.archived_at) THEN
        RETURN NEW;
    END IF;
    -- Lock the conversation, the owner's and guest's memberships (user_id order)
    -- and the guest's participant row, so a write serializes with chat deletion,
    -- deactivation and removal: the revocation paths cannot miss an uncommitted
    -- state row, and a write that waits is re-checked after they commit.
    SELECT * INTO c FROM chat_app.conversations WHERE id = NEW.conversation_id FOR SHARE;
    IF c.id IS NULL OR c.deleted_at IS NOT NULL THEN
        RAISE EXCEPTION 'User state requires a conversation that is not deleted';
    END IF;
    SELECT organization_id INTO org FROM chat_app.workspaces WHERE id = c.workspace_id;
    IF org IS DISTINCT FROM NEW.organization_id THEN
        RAISE EXCEPTION 'User state organization must match the conversation workspace';
    END IF;
    IF org IS NULL THEN
        IF NEW.user_id <> c.owner_user_id THEN
            RAISE EXCEPTION 'User state requires the owner or a participant';
        END IF;
    ELSE
        PERFORM 1 FROM chat_app.organization_members m
            WHERE m.organization_id = org AND m.user_id IN (NEW.user_id, c.owner_user_id)
            ORDER BY m.user_id FOR SHARE;
        IF NEW.user_id <> c.owner_user_id THEN
            PERFORM 1 FROM chat_app.conversation_participants p
                WHERE p.conversation_id = NEW.conversation_id AND p.user_id = NEW.user_id FOR SHARE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'User state requires the owner or a participant';
            END IF;
        END IF;
        -- The owner's own state needs only the owner's active membership: a
        -- locked account keeps it (access is refused at authentication), and only
        -- leaving the organization revokes it. A participant's state also needs
        -- both accounts active, so a locked owner still ends everyone else's.
        IF NEW.user_id = c.owner_user_id THEN
            IF NOT EXISTS (SELECT 1 FROM chat_app.organization_members m
                WHERE m.organization_id = org AND m.user_id = NEW.user_id AND m.is_active) THEN
                RAISE EXCEPTION 'User state requires active organization members';
            END IF;
        ELSIF NOT EXISTS (SELECT 1 FROM chat_app.organization_members m
            JOIN chat_app.users u ON u.id = m.user_id AND u.is_active
            WHERE m.organization_id = org AND m.user_id = NEW.user_id AND m.is_active)
           OR NOT EXISTS (SELECT 1 FROM chat_app.organization_members m
            JOIN chat_app.users u ON u.id = m.user_id AND u.is_active
            WHERE m.organization_id = org AND m.user_id = c.owner_user_id AND m.is_active) THEN
            RAISE EXCEPTION 'User state requires active organization members';
        END IF;
    END IF;
    IF NEW.folder_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM chat_app.conversation_folders f
        WHERE f.id = NEW.folder_id AND f.owner_user_id = NEW.user_id AND f.workspace_id = c.workspace_id) THEN
        RAISE EXCEPTION 'Folder must belong to the user in the conversation workspace';
    END IF;
    RETURN NEW;
END;
$$;

-- migrate:down
CREATE OR REPLACE FUNCTION chat_app.guard_user_state_scope() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE c chat_app.conversations%ROWTYPE; org uuid;
BEGIN
    IF TG_OP = 'UPDATE' AND (NEW.conversation_id, NEW.user_id, NEW.organization_id)
        IS DISTINCT FROM (OLD.conversation_id, OLD.user_id, OLD.organization_id) THEN
        RAISE EXCEPTION 'User state identity is immutable';
    END IF;
    -- Clearing only the folder (the folder was deleted, ON DELETE SET NULL) is
    -- cleanup, not a grant: it must work even when the owner was deactivated.
    IF TG_OP = 'UPDATE' AND NEW.folder_id IS NULL AND OLD.folder_id IS NOT NULL
        AND (NEW.pinned_at, NEW.archived_at) IS NOT DISTINCT FROM (OLD.pinned_at, OLD.archived_at) THEN
        RETURN NEW;
    END IF;
    -- Lock the conversation, the owner's and guest's memberships (user_id order)
    -- and the guest's participant row, so a write serializes with chat deletion,
    -- deactivation and removal: the revocation paths cannot miss an uncommitted
    -- state row, and a write that waits is re-checked after they commit.
    SELECT * INTO c FROM chat_app.conversations WHERE id = NEW.conversation_id FOR SHARE;
    IF c.id IS NULL OR c.deleted_at IS NOT NULL THEN
        RAISE EXCEPTION 'User state requires a conversation that is not deleted';
    END IF;
    SELECT organization_id INTO org FROM chat_app.workspaces WHERE id = c.workspace_id;
    IF org IS DISTINCT FROM NEW.organization_id THEN
        RAISE EXCEPTION 'User state organization must match the conversation workspace';
    END IF;
    IF org IS NULL THEN
        IF NEW.user_id <> c.owner_user_id THEN
            RAISE EXCEPTION 'User state requires the owner or a participant';
        END IF;
    ELSE
        PERFORM 1 FROM chat_app.organization_members m
            WHERE m.organization_id = org AND m.user_id IN (NEW.user_id, c.owner_user_id)
            ORDER BY m.user_id FOR SHARE;
        IF NEW.user_id <> c.owner_user_id THEN
            PERFORM 1 FROM chat_app.conversation_participants p
                WHERE p.conversation_id = NEW.conversation_id AND p.user_id = NEW.user_id FOR SHARE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'User state requires the owner or a participant';
            END IF;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM chat_app.organization_members m
            JOIN chat_app.users u ON u.id = m.user_id AND u.is_active
            WHERE m.organization_id = org AND m.user_id = NEW.user_id AND m.is_active)
           OR NOT EXISTS (SELECT 1 FROM chat_app.organization_members m
            JOIN chat_app.users u ON u.id = m.user_id AND u.is_active
            WHERE m.organization_id = org AND m.user_id = c.owner_user_id AND m.is_active) THEN
            RAISE EXCEPTION 'User state requires active organization members';
        END IF;
    END IF;
    IF NEW.folder_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM chat_app.conversation_folders f
        WHERE f.id = NEW.folder_id AND f.owner_user_id = NEW.user_id AND f.workspace_id = c.workspace_id) THEN
        RAISE EXCEPTION 'Folder must belong to the user in the conversation workspace';
    END IF;
    RETURN NEW;
END;
$$;
