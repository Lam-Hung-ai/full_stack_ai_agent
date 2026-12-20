"use client";

import { useEffect, useState } from "react";
import { ChevronDownIcon, Share2Icon, UsersIcon } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { useCurrentWorkspace, useWorkspaces } from "@/features/workspaces";
import type { Conversation } from "../types/chat.types";
import { ConversationActionsMenu } from "./conversation-actions-menu";
import { ParticipantsDialog } from "./participants-dialog";
import { ShareDialog } from "./share-dialog";

/**
 * Top bar of an open chat: its title opens the chat's menu; share on the
 * right. A chat of an organization can also be shared live ("Chia sẻ chung"):
 * its owner manages who is in it, the others only see the list.
 */
export function ChatHeader({ conversation }: { conversation?: Conversation }) {
  const isPersonal = useCurrentWorkspace()?.kind === "personal";
  // The chat's own workspace: an invited member may have another one open.
  const workspace = useWorkspaces().data?.data.find(
    (item) => item.id === conversation?.workspace_id,
  );
  const [dialog, setDialog] = useState<"share" | "participants" | null>(null);
  const title = conversation?.title;
  const isOwner = conversation?.is_owner ?? true;

  // The browser tab shows the chat's name while it is open.
  useEffect(() => {
    if (!title) return;
    const previous = document.title;
    document.title = title;
    return () => {
      document.title = previous;
    };
  }, [title]);

  return (
    <PageHeader
      className="border-b"
      end={
        conversation && (
          <>
            {workspace?.kind === "organization" && (
              <Button onClick={() => setDialog("participants")} variant="ghost">
                <UsersIcon />
                Chia sẻ chung
              </Button>
            )}
            {isOwner && (
              <Button onClick={() => setDialog("share")} variant="ghost">
                <Share2Icon />
                Chia sẻ
              </Button>
            )}
          </>
        )
      }
    >
      {conversation && (
        <ConversationActionsMenu
          canManage={isOwner}
          conversation={conversation}
          workspaceId={conversation.workspace_id}
        >
          {/* The default size: 14px like the rest of the interface. */}
          <Button className="min-w-0 max-w-full" variant="ghost">
            <span className="truncate">{conversation.title}</span>
            <ChevronDownIcon className="text-muted-foreground" />
          </Button>
        </ConversationActionsMenu>
      )}
      {dialog === "share" && conversation && (
        <ShareDialog
          conversationId={conversation.id}
          isPersonal={isPersonal}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog === "participants" && conversation && (
        <ParticipantsDialog
          canManage={isOwner}
          conversationId={conversation.id}
          onClose={() => setDialog(null)}
          organizationId={workspace?.organization_id ?? null}
        />
      )}
    </PageHeader>
  );
}
