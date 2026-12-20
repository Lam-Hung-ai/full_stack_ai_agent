-- migrate:up
-- Shared live conversations (expand only): participants, per-user state, turn
-- author, revocation triggers, and file-scope / read-eligibility updates for
-- participants. Nothing in the application reads these objects yet.
CREATE TABLE chat_app.conversation_participants (
    conversation_id uuid NOT NULL,
    user_id uuid NOT NULL,
    organization_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT conversation_participants_pkey PRIMARY KEY (conversation_id, user_id),
    CONSTRAINT conversation_participants_conversation_fkey FOREIGN KEY (conversation_id)
        REFERENCES chat_app.conversations(id) ON DELETE CASCADE,
    CONSTRAINT conversation_participants_member_fkey FOREIGN KEY (organization_id, user_id)
        REFERENCES chat_app.organization_members(organization_id, user_id) ON DELETE CASCADE
);

CREATE INDEX conversation_participants_user_idx
    ON chat_app.conversation_participants (user_id, organization_id);

COMMENT ON TABLE chat_app.conversation_participants IS 'Active organization members invited by the owner into one live organization-workspace conversation. Participants read and write the live conversation with their own permissions; the owner is not listed. Rows are revoked when the chat is deleted or the owner/participant leaves the organization. A snapshot share is never a participant grant.';
COMMENT ON COLUMN chat_app.conversation_participants.organization_id IS 'Organization of the conversation workspace; enforced equal by trigger and tied to organization_members.';

CREATE TABLE chat_app.conversation_user_state (
    conversation_id uuid NOT NULL,
    user_id uuid NOT NULL,
    organization_id uuid,
    pinned_at timestamp with time zone,
    archived_at timestamp with time zone,
    folder_id uuid,
    CONSTRAINT conversation_user_state_pkey PRIMARY KEY (conversation_id, user_id),
    CONSTRAINT conversation_user_state_conversation_fkey FOREIGN KEY (conversation_id)
        REFERENCES chat_app.conversations(id) ON DELETE CASCADE,
    CONSTRAINT conversation_user_state_member_fkey FOREIGN KEY (organization_id, user_id)
        REFERENCES chat_app.organization_members(organization_id, user_id) ON DELETE CASCADE,
    CONSTRAINT conversation_user_state_folder_fkey FOREIGN KEY (folder_id)
        REFERENCES chat_app.conversation_folders(id) ON DELETE SET NULL (folder_id)
);

CREATE INDEX conversation_user_state_user_idx
    ON chat_app.conversation_user_state (user_id, organization_id);
CREATE INDEX conversation_user_state_folder_idx
    ON chat_app.conversation_user_state (folder_id) WHERE folder_id IS NOT NULL;

COMMENT ON TABLE chat_app.conversation_user_state IS 'Per-user pin/archive/folder of a conversation, for the owner and for every participant. Deleted together with the participant row on revocation. organization_id is NULL only for personal-workspace conversations.';
COMMENT ON COLUMN chat_app.conversation_user_state.folder_id IS 'Folder owned by user_id in the conversation workspace; cleared when the folder is deleted.';

ALTER TABLE chat_app.turns ADD COLUMN author_user_id uuid;
ALTER TABLE chat_app.turns ADD CONSTRAINT turns_author_user_id_fkey
    FOREIGN KEY (author_user_id) REFERENCES chat_app.users(id) ON DELETE RESTRICT;
COMMENT ON COLUMN chat_app.turns.author_user_id IS 'User who sent the turn. NULL on legacy rows and means the conversation owner; terminal turns are immutable, so it is not backfilled.';

CREATE FUNCTION chat_app.guard_participant_scope() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE c chat_app.conversations%ROWTYPE; org uuid;
BEGIN
    IF TG_OP = 'UPDATE' AND (NEW.conversation_id, NEW.user_id, NEW.organization_id)
        IS DISTINCT FROM (OLD.conversation_id, OLD.user_id, OLD.organization_id) THEN
        RAISE EXCEPTION 'Participant identity is immutable';
    END IF;
    IF TG_OP = 'INSERT' THEN
        -- Lock the conversation, then the owner's and guest's membership rows (in
        -- user_id order) so the grant serializes with deletion and deactivation:
        -- the revocation triggers cannot miss an uncommitted grant, and a
        -- concurrent deactivation is re-checked after it commits.
        SELECT * INTO c FROM chat_app.conversations WHERE id = NEW.conversation_id FOR SHARE;
        IF c.id IS NULL OR c.deleted_at IS NOT NULL THEN
            RAISE EXCEPTION 'Participants require an existing conversation';
        END IF;
        SELECT organization_id INTO org FROM chat_app.workspaces WHERE id = c.workspace_id;
        IF org IS NULL OR org <> NEW.organization_id THEN
            RAISE EXCEPTION 'Participants exist only in the organization workspace of the conversation';
        END IF;
        IF NEW.user_id = c.owner_user_id THEN
            RAISE EXCEPTION 'The owner is not a participant';
        END IF;
        PERFORM 1 FROM chat_app.organization_members m
            WHERE m.organization_id = org AND m.user_id IN (NEW.user_id, c.owner_user_id)
            ORDER BY m.user_id FOR SHARE;
        IF NOT EXISTS (SELECT 1 FROM chat_app.organization_members m
            JOIN chat_app.users u ON u.id = m.user_id AND u.is_active
            WHERE m.organization_id = org AND m.user_id = NEW.user_id AND m.is_active) THEN
            RAISE EXCEPTION 'Participant must be an active organization member';
        END IF;
        IF NOT EXISTS (SELECT 1 FROM chat_app.organization_members m
            JOIN chat_app.users u ON u.id = m.user_id AND u.is_active
            WHERE m.organization_id = org AND m.user_id = c.owner_user_id AND m.is_active) THEN
            RAISE EXCEPTION 'Conversation owner must be an active organization member';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER guard_scope BEFORE INSERT OR UPDATE ON chat_app.conversation_participants
    FOR EACH ROW EXECUTE FUNCTION chat_app.guard_participant_scope();

CREATE FUNCTION chat_app.guard_user_state_scope() RETURNS trigger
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

CREATE TRIGGER guard_scope BEFORE INSERT OR UPDATE ON chat_app.conversation_user_state
    FOR EACH ROW EXECUTE FUNCTION chat_app.guard_user_state_scope();

-- Revocation: deleting a chat drops its participants and per-user state;
-- a member who leaves (or is deactivated) loses their participation and state
-- in that organization, and the chats they own lose all participants.
CREATE FUNCTION chat_app.revoke_deleted_conversation_participants() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    DELETE FROM chat_app.conversation_participants WHERE conversation_id = NEW.id;
    DELETE FROM chat_app.conversation_user_state WHERE conversation_id = NEW.id;
    RETURN NULL;
END;
$$;

CREATE TRIGGER revoke_participants AFTER UPDATE OF deleted_at ON chat_app.conversations
    FOR EACH ROW WHEN (old.deleted_at IS NULL AND new.deleted_at IS NOT NULL)
    EXECUTE FUNCTION chat_app.revoke_deleted_conversation_participants();

CREATE FUNCTION chat_app.revoke_departed_member_participation() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    DELETE FROM chat_app.conversation_participants cp
    WHERE cp.organization_id = OLD.organization_id
      AND (cp.user_id = OLD.user_id OR cp.conversation_id IN (
          SELECT c.id FROM chat_app.conversations c
          JOIN chat_app.workspaces w ON w.id = c.workspace_id
          WHERE w.organization_id = OLD.organization_id AND c.owner_user_id = OLD.user_id));
    DELETE FROM chat_app.conversation_user_state us
    WHERE us.organization_id = OLD.organization_id
      AND (us.user_id = OLD.user_id OR us.conversation_id IN (
          SELECT c.id FROM chat_app.conversations c
          JOIN chat_app.workspaces w ON w.id = c.workspace_id
          WHERE w.organization_id = OLD.organization_id AND c.owner_user_id = OLD.user_id));
    RETURN NULL;
END;
$$;

CREATE TRIGGER revoke_participants AFTER UPDATE OF is_active ON chat_app.organization_members
    FOR EACH ROW WHEN (old.is_active AND NOT new.is_active)
    EXECUTE FUNCTION chat_app.revoke_departed_member_participation();

CREATE TRIGGER revoke_participants_on_delete AFTER DELETE ON chat_app.organization_members
    FOR EACH ROW EXECUTE FUNCTION chat_app.revoke_departed_member_participation();

-- File scope: files uploaded by a participant may be linked to turns of that
-- conversation only; files of other chats/owners stay refused.
DROP FUNCTION chat_app.assert_chat_file_scope(uuid, uuid, uuid);

CREATE FUNCTION chat_app.assert_chat_file_scope(p_file uuid, p_workspace uuid, p_owner uuid, p_conversation uuid DEFAULT NULL) RETURNS void
    LANGUAGE plpgsql
    AS $$
DECLARE f chat_app.stored_files%ROWTYPE;
BEGIN
    SELECT * INTO f FROM chat_app.stored_files WHERE id = p_file FOR UPDATE;
    IF NOT FOUND OR f.visibility <> 'private' OR f.deleted_at IS NOT NULL THEN
        RAISE EXCEPTION 'Chat requires a non-deleted private stored object';
    END IF;
    IF f.uploaded_by IS DISTINCT FROM p_owner THEN
        -- A first link needs the backend-issued final key of this workspace and
        -- this very file; otherwise an unattached private file of another
        -- workspace would be pulled into this chat and become readable by its owner.
        IF NOT EXISTS (SELECT 1 FROM chat_app.turn_files mf JOIN chat_app.turns m ON m.id = mf.turn_id
                WHERE mf.stored_file_id = p_file AND m.conversation_id = p_conversation)
           AND f.object_key IS DISTINCT FROM 'private/workspaces/' || p_workspace::text || '/files/' || p_file::text THEN
            RAISE EXCEPTION 'Participant object must belong to the conversation workspace';
        END IF;
        IF p_conversation IS NULL OR NOT (
            EXISTS (SELECT 1 FROM chat_app.conversation_participants cp
                WHERE cp.conversation_id = p_conversation AND cp.user_id = f.uploaded_by)
            OR EXISTS (SELECT 1 FROM chat_app.turn_files mf JOIN chat_app.turns m ON m.id = mf.turn_id
                WHERE mf.stored_file_id = p_file AND m.conversation_id = p_conversation)
        ) THEN
            RAISE EXCEPTION 'First-party chat object must be attributed to conversation owner or a participant; copies use new objects';
        END IF;
        IF EXISTS (SELECT 1 FROM chat_app.turn_files mf JOIN chat_app.turns m ON m.id = mf.turn_id
            WHERE mf.stored_file_id = p_file AND m.conversation_id <> p_conversation) THEN
            RAISE EXCEPTION 'Participant object cannot be reused across conversations';
        END IF;
    END IF;
    IF EXISTS (
        SELECT 1 FROM chat_app.turn_files mf JOIN chat_app.turns m ON m.id = mf.turn_id
        JOIN chat_app.conversations c ON c.id = m.conversation_id
        WHERE mf.stored_file_id = p_file AND (c.workspace_id, c.owner_user_id) <> (p_workspace, p_owner)
    ) OR EXISTS (
        SELECT 1 FROM chat_app.share_snapshot_files sf
        JOIN chat_app.share_snapshots ss ON ss.id = sf.snapshot_id
        JOIN chat_app.conversation_shares s ON s.id = ss.share_id
        JOIN chat_app.conversations c ON c.id = s.source_conversation_id
        WHERE sf.stored_file_id = p_file AND (c.workspace_id, c.owner_user_id) <> (p_workspace, p_owner)
    ) OR EXISTS (
        SELECT 1 FROM chat_app.conversation_copy_files cf
        JOIN chat_app.conversation_copy_jobs j ON j.id = cf.job_id
        WHERE cf.target_stored_file_id = p_file
          AND (j.target_workspace_id, j.requested_by) <> (p_workspace, p_owner)
    ) THEN RAISE EXCEPTION 'Stored object cannot be reused across chat owners/workspaces'; END IF;
END;
$$;

CREATE OR REPLACE FUNCTION chat_app.guard_turn_file() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE mid uuid; cid uuid; wid uuid; uid uuid; state text;
BEGIN
    IF TG_OP = 'UPDATE' THEN RAISE EXCEPTION 'Replace links with delete/insert while turn is nonterminal'; END IF;
    mid := CASE WHEN TG_OP = 'DELETE' THEN OLD.turn_id ELSE NEW.turn_id END;
    SELECT conversation_id INTO cid FROM chat_app.turns WHERE id = mid;
    IF NOT FOUND THEN RAISE EXCEPTION 'Message not found'; END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(cid::text, 42));
    SELECT m.status, c.workspace_id, c.owner_user_id INTO state, wid, uid
        FROM chat_app.turns m JOIN chat_app.conversations c ON c.id = m.conversation_id
        WHERE m.id = mid FOR UPDATE OF m;
    IF state IN ('completed','failed','cancelled') THEN
        RAISE EXCEPTION 'Terminal turn file links are immutable; attach before finalization';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    PERFORM chat_app.assert_chat_file_scope(NEW.stored_file_id, wid, uid, cid);
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION chat_app.guard_snapshot_file() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE wid uuid; uid uuid; cid uuid;
BEGIN
    SELECT c.workspace_id, c.owner_user_id, c.id INTO wid, uid, cid
        FROM chat_app.share_snapshots ss JOIN chat_app.conversation_shares s ON s.id = ss.share_id
        JOIN chat_app.conversations c ON c.id = s.source_conversation_id WHERE ss.id = NEW.snapshot_id;
    IF NOT FOUND OR wid <> NEW.workspace_id THEN RAISE EXCEPTION 'Snapshot file scope mismatch'; END IF;
    PERFORM chat_app.assert_chat_file_scope(NEW.stored_file_id, wid, uid, cid);
    IF NOT EXISTS (SELECT 1 FROM chat_app.turn_files mf JOIN chat_app.turns m ON m.id = mf.turn_id
        WHERE mf.stored_file_id = NEW.stored_file_id AND m.conversation_id = cid) THEN
        RAISE EXCEPTION 'Snapshot file must belong to source conversation';
    END IF;
    RETURN NEW;
END;
$$;

-- Live read eligibility: owner, or an invited participant while both they and
-- the owner are active members of an active organization.
CREATE OR REPLACE FUNCTION chat_app.can_read_conversation(p_user uuid, p_conversation uuid) RETURNS boolean
    LANGUAGE sql STABLE
    AS $$
    SELECT EXISTS (
        SELECT 1 FROM chat_app.conversations c JOIN chat_app.workspaces w ON w.id = c.workspace_id
        JOIN chat_app.users u ON u.id = p_user AND u.is_active
        WHERE c.id = p_conversation AND c.deleted_at IS NULL
          AND NOT EXISTS (SELECT 1 FROM chat_app.conversation_copy_jobs j
              WHERE j.target_conversation_id = c.id AND j.status <> 'completed')
          AND (
              (c.owner_user_id = p_user AND (w.personal_user_id = p_user OR EXISTS (
                  SELECT 1 FROM chat_app.organization_members m JOIN chat_app.organizations o ON o.id = m.organization_id
                  WHERE m.organization_id = w.organization_id AND m.user_id = p_user AND m.is_active AND o.is_active)))
              OR (w.organization_id IS NOT NULL
                  AND EXISTS (SELECT 1 FROM chat_app.conversation_participants cp
                      WHERE cp.conversation_id = c.id AND cp.user_id = p_user)
                  AND EXISTS (SELECT 1 FROM chat_app.organizations o WHERE o.id = w.organization_id AND o.is_active)
                  AND EXISTS (SELECT 1 FROM chat_app.organization_members m
                      WHERE m.organization_id = w.organization_id AND m.user_id = p_user AND m.is_active)
                  AND EXISTS (SELECT 1 FROM chat_app.organization_members m
                      JOIN chat_app.users ou ON ou.id = m.user_id AND ou.is_active
                      WHERE m.organization_id = w.organization_id AND m.user_id = c.owner_user_id AND m.is_active))
          )
    );
$$;

COMMENT ON FUNCTION chat_app.can_read_conversation(p_user uuid, p_conversation uuid) IS 'Live read eligibility: the owner, or a participant listed in conversation_participants while the participant and the owner are active members of an active organization and the chat is not deleted. A share snapshot is never a grant.';
COMMENT ON FUNCTION chat_app.can_read_share(p_user uuid, p_share uuid) IS 'Eligibility after resolving link token. Org membership must be checked on every request. A share is NOT a grant to the live source conversation; live access comes only from conversation_participants (can_read_conversation).';
COMMENT ON TABLE chat_app.conversations IS 'One owner per conversation; owner may invite organization members through conversation_participants. Pin/archive/folder are per user in conversation_user_state; the legacy columns here are kept until the cutover. current_turn_id is saved branch tip, not a live execution ID.';

-- migrate:down
DROP TRIGGER revoke_participants_on_delete ON chat_app.organization_members;
DROP TRIGGER revoke_participants ON chat_app.organization_members;
DROP TRIGGER revoke_participants ON chat_app.conversations;
DROP FUNCTION chat_app.revoke_departed_member_participation();
DROP FUNCTION chat_app.revoke_deleted_conversation_participants();
DROP TABLE chat_app.conversation_user_state;
DROP TABLE chat_app.conversation_participants;
DROP FUNCTION chat_app.guard_user_state_scope();
DROP FUNCTION chat_app.guard_participant_scope();
ALTER TABLE chat_app.turns DROP CONSTRAINT turns_author_user_id_fkey;
ALTER TABLE chat_app.turns DROP COLUMN author_user_id;
DROP FUNCTION chat_app.assert_chat_file_scope(uuid, uuid, uuid, uuid);

CREATE FUNCTION chat_app.assert_chat_file_scope(p_file uuid, p_workspace uuid, p_owner uuid) RETURNS void
    LANGUAGE plpgsql
    AS $$
DECLARE f chat_app.stored_files%ROWTYPE;
BEGIN
    SELECT * INTO f FROM chat_app.stored_files WHERE id = p_file FOR UPDATE;
    IF NOT FOUND OR f.visibility <> 'private' OR f.deleted_at IS NOT NULL THEN
        RAISE EXCEPTION 'Chat requires a non-deleted private stored object';
    END IF;
    IF f.uploaded_by IS DISTINCT FROM p_owner THEN
        RAISE EXCEPTION 'First-party chat object must be attributed to conversation owner; copies use new objects';
    END IF;
    IF EXISTS (
        SELECT 1 FROM chat_app.turn_files mf JOIN chat_app.turns m ON m.id = mf.turn_id
        JOIN chat_app.conversations c ON c.id = m.conversation_id
        WHERE mf.stored_file_id = p_file AND (c.workspace_id, c.owner_user_id) <> (p_workspace, p_owner)
    ) OR EXISTS (
        SELECT 1 FROM chat_app.share_snapshot_files sf
        JOIN chat_app.share_snapshots ss ON ss.id = sf.snapshot_id
        JOIN chat_app.conversation_shares s ON s.id = ss.share_id
        JOIN chat_app.conversations c ON c.id = s.source_conversation_id
        WHERE sf.stored_file_id = p_file AND (c.workspace_id, c.owner_user_id) <> (p_workspace, p_owner)
    ) OR EXISTS (
        SELECT 1 FROM chat_app.conversation_copy_files cf
        JOIN chat_app.conversation_copy_jobs j ON j.id = cf.job_id
        WHERE cf.target_stored_file_id = p_file
          AND (j.target_workspace_id, j.requested_by) <> (p_workspace, p_owner)
    ) THEN RAISE EXCEPTION 'Stored object cannot be reused across chat owners/workspaces'; END IF;
END;
$$;

CREATE OR REPLACE FUNCTION chat_app.guard_turn_file() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE mid uuid; cid uuid; wid uuid; uid uuid; state text;
BEGIN
    IF TG_OP = 'UPDATE' THEN RAISE EXCEPTION 'Replace links with delete/insert while turn is nonterminal'; END IF;
    mid := CASE WHEN TG_OP = 'DELETE' THEN OLD.turn_id ELSE NEW.turn_id END;
    SELECT conversation_id INTO cid FROM chat_app.turns WHERE id = mid;
    IF NOT FOUND THEN RAISE EXCEPTION 'Message not found'; END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(cid::text, 42));
    SELECT m.status, c.workspace_id, c.owner_user_id INTO state, wid, uid
        FROM chat_app.turns m JOIN chat_app.conversations c ON c.id = m.conversation_id
        WHERE m.id = mid FOR UPDATE OF m;
    IF state IN ('completed','failed','cancelled') THEN
        RAISE EXCEPTION 'Terminal turn file links are immutable; attach before finalization';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    PERFORM chat_app.assert_chat_file_scope(NEW.stored_file_id, wid, uid);
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION chat_app.guard_snapshot_file() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE wid uuid; uid uuid; cid uuid;
BEGIN
    SELECT c.workspace_id, c.owner_user_id, c.id INTO wid, uid, cid
        FROM chat_app.share_snapshots ss JOIN chat_app.conversation_shares s ON s.id = ss.share_id
        JOIN chat_app.conversations c ON c.id = s.source_conversation_id WHERE ss.id = NEW.snapshot_id;
    IF NOT FOUND OR wid <> NEW.workspace_id THEN RAISE EXCEPTION 'Snapshot file scope mismatch'; END IF;
    PERFORM chat_app.assert_chat_file_scope(NEW.stored_file_id, wid, uid);
    IF NOT EXISTS (SELECT 1 FROM chat_app.turn_files mf JOIN chat_app.turns m ON m.id = mf.turn_id
        WHERE mf.stored_file_id = NEW.stored_file_id AND m.conversation_id = cid) THEN
        RAISE EXCEPTION 'Snapshot file must belong to source conversation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION chat_app.can_read_conversation(p_user uuid, p_conversation uuid) RETURNS boolean
    LANGUAGE sql STABLE
    AS $$
    SELECT EXISTS (
        SELECT 1 FROM chat_app.conversations c JOIN chat_app.workspaces w ON w.id = c.workspace_id
        JOIN chat_app.users u ON u.id = p_user AND u.is_active
        WHERE c.id = p_conversation AND c.owner_user_id = p_user AND c.deleted_at IS NULL
          AND NOT EXISTS (SELECT 1 FROM chat_app.conversation_copy_jobs j
              WHERE j.target_conversation_id = c.id AND j.status <> 'completed')
          AND (w.personal_user_id = p_user OR EXISTS (
              SELECT 1 FROM chat_app.organization_members m JOIN chat_app.organizations o ON o.id = m.organization_id
              WHERE m.organization_id = w.organization_id AND m.user_id = p_user AND m.is_active AND o.is_active))
    );
$$;

COMMENT ON FUNCTION chat_app.can_read_share(p_user uuid, p_share uuid) IS 'Eligibility after resolving link token. Org membership must be checked on every request. A share is NOT a grant to the live source conversation.';
COMMENT ON TABLE chat_app.conversations IS 'One owner per conversation; pin/archive/folder stored here. current_turn_id is saved branch tip, not a live execution ID.';
COMMENT ON FUNCTION chat_app.can_read_conversation(p_user uuid, p_conversation uuid) IS NULL;
