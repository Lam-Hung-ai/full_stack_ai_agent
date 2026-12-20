"use client";

import { useEffect, useMemo } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { Spinner } from "@/components/ui/spinner";
import { useSession } from "@/features/auth";
import { useWorkspaces } from "@/features/workspaces";
import { useConversationChat } from "../hooks/use-conversation-chat";
import { useConversation } from "../hooks/use-conversations";
import { useParticipants } from "../hooks/use-participants";
import { useRouteShown } from "../hooks/use-route-shown";
import { usePendingMessageStore } from "../stores/pending-message-store";
import { chatErrorMessage } from "../utils/history";
import { isSharedChat } from "../utils/participants";
import { ChatComposer, ChatFooter } from "./chat-composer";
import { ChatEmptyState } from "./chat-empty-state";
import { ChatHeader } from "./chat-header";
import { ChatMessages } from "./chat-messages";
import { QuestionPanel } from "./question-panel";
import { conversationFiles } from "./message-files";

export function ConversationScreen({
  conversationId,
  turnId = null,
}: {
  conversationId: string;
  /** Open the branch through this turn instead of the saved one. */
  turnId?: string | null;
}) {
  const conversation = useConversation(conversationId);
  const user = useSession().data?.user;
  const viewer = useMemo(
    () => (user ? { user_id: user.id, display_name: user.name } : null),
    [user],
  );
  const isOwner = conversation.data?.is_owner;
  const inOrganization =
    useWorkspaces().data?.data.find((item) => item.id === conversation.data?.workspace_id)
      ?.kind === "organization";
  // Only an owner's chat of an organization may have invited members.
  const participants = useParticipants(conversationId, isOwner === true && inOrganization);
  const shared = isSharedChat(isOwner, participants.data?.data);
  const chat = useConversationChat(conversationId, turnId, { pollIdle: shared, viewer });
  const fileSource = useMemo(() => conversationFiles(conversationId), [conversationId]);
  const take = usePendingMessageStore((state) => state.take);
  const shown = useRouteShown();
  const { isReady, sendTurn, editTurn, regenerate, answerInterrupt, switchBranch, stop } = chat;

  // The question typed on the new-chat screen, sent once the chat is ready.
  useEffect(() => {
    if (!isReady) return;
    const draft = take(conversationId);
    if (draft) void sendTurn(draft);
  }, [conversationId, isReady, sendTurn, take]);

  if (chat.isLoading) {
    return (
      <div className="flex h-full flex-col">
        <ChatHeader />
        <div className="flex flex-1 items-center justify-center" aria-busy="true">
          <Spinner aria-label="Đang tải cuộc trò chuyện" />
        </div>
      </div>
    );
  }
  if (chat.accessLost) {
    return (
      <div className="flex h-full flex-col">
        <ChatHeader />
        <Empty>
          <EmptyHeader>
            <EmptyTitle>
              <h2>Không còn quyền truy cập</h2>
            </EmptyTitle>
            <EmptyDescription>Bạn không còn quyền truy cập cuộc trò chuyện này.</EmptyDescription>
          </EmptyHeader>
        </Empty>
      </div>
    );
  }
  if (chat.loadError) {
    return (
      <div className="flex h-full flex-col">
        <ChatHeader />
        <div className="mx-auto w-full max-w-3xl p-4">
          <Alert variant="destructive">
            <AlertDescription>
              Không tìm thấy cuộc trò chuyện hoặc bạn không có quyền xem.
            </AlertDescription>
          </Alert>
        </div>
      </div>
    );
  }

  const locked = chat.isBusy || chat.remoteTurnRunning || chat.isSwitching;
  const composerLocked = locked || chat.waitingForUser;
  const pending = chat.pendingQuestion;
  return (
    <div className="flex h-full flex-col">
      <ChatHeader conversation={conversation.data} />
      <ChatMessages
        fileSource={fileSource}
        actions={{
          onEdit: (id, text) => void editTurn(id, text),
          onRegenerate: (id) => void regenerate(id),
          onSwitch: switchBranch,
          onAnswer: answerInterrupt,
          drafts: chat.drafts,
        }}
        empty={<ChatEmptyState />}
        isBusy={locked}
        rows={chat.rows}
        // A shared chat keeps everyone's history in view: the question just
        // sent is not moved to the top (that scrolls what the others wrote
        // out of view); the view follows the end instead.
        sentQuestionId={shared ? null : chat.sentQuestionId}
        showAuthors={shared}
        viewerId={viewer?.user_id}
        waitingForUser={chat.waitingForUser}
      />
      <ChatFooter>
        {chat.waitingForOther && (
          <p className="py-2 text-muted-foreground text-sm">
            Agent đang chờ người gửi lượt này trả lời câu hỏi ở trên.
          </p>
        )}
        {chat.waitingForUser && !chat.waitingForOther && !pending && (
          <p className="py-2 text-muted-foreground text-sm">
            Agent đang chờ bạn quyết định ở trên. Bấm dừng để bỏ qua và hỏi câu khác.
          </p>
        )}
        {chat.error && (
          <Alert variant="destructive">
            <AlertDescription>{chatErrorMessage(chat.error)}</AlertDescription>
          </Alert>
        )}
        {pending ? (
          <QuestionPanel
            interaction={pending.interaction}
            key={pending.interaction.interrupt_id}
            onAnswer={(answer) =>
              answerInterrupt(pending.assistantTurnId, pending.interaction.interrupt_id, answer)
            }
            onSkip={chat.canStop ? () => void stop() : undefined}
          />
        ) : (
          // A page Next.js keeps hidden drops its composer (see useRouteShown).
          shown && (
            <ChatComposer
              disabled={composerLocked}
              lockedReason={chat.turnElsewhere ? "Đang có lượt chạy" : undefined}
              onStop={chat.canStop ? () => void stop() : undefined}
              onSubmit={sendTurn}
              status={chat.status}
              workspaceId={conversation.data?.workspace_id}
            />
          )
        )}
      </ChatFooter>
    </div>
  );
}
