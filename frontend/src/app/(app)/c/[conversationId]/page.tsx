import { Suspense } from "react";
import { dehydrate, HydrationBoundary, QueryClient } from "@tanstack/react-query";
import { Spinner } from "@/components/ui/spinner";
import { ConversationScreen } from "@/features/chat";
import { chatKeys } from "@/features/chat/utils/chat-keys";
import {
  conversationsGetConversation,
  conversationsGetHistory,
} from "@/generated/api/hooks/conversations/conversations";
import { serverAuthHeaders } from "@/lib/auth/server";

/**
 * The chat's metadata and its saved branch, read on the server for a signed-in
 * visitor so the conversation is in the first HTML. A failure (the access token
 * ran out, no such chat) seeds nothing and the screen loads it in the browser,
 * where a refresh and the error states already exist.
 */
async function Conversation({
  params,
  searchParams,
}: Pick<PageProps<"/c/[conversationId]">, "params" | "searchParams">) {
  const { conversationId } = await params;
  // `t`: open the branch through this turn (a search result).
  const { t } = await searchParams;
  const turnId = typeof t === "string" ? t : null;

  const queryClient = new QueryClient();
  const headers = await serverAuthHeaders();
  if (headers) {
    await Promise.all([
      queryClient.prefetchQuery({
        queryKey: chatKeys.conversation(conversationId),
        queryFn: () => conversationsGetConversation(conversationId, { headers }),
      }),
      queryClient.prefetchQuery({
        queryKey: chatKeys.history(conversationId, turnId),
        queryFn: () =>
          conversationsGetHistory(conversationId, { from_turn_id: turnId ?? undefined }, { headers }),
      }),
    ]);
  }

  // Keyed so switching chats (or results) starts from a fresh agent and history.
  return (
    <HydrationBoundary state={dehydrate(queryClient)}>
      <ConversationScreen
        conversationId={conversationId}
        key={`${conversationId}:${turnId ?? ""}`}
        turnId={turnId}
      />
    </HydrationBoundary>
  );
}

export default function Page({ params, searchParams }: PageProps<"/c/[conversationId]">) {
  return (
    <Suspense
      fallback={
        <div className="flex h-full items-center justify-center" aria-busy="true">
          <Spinner aria-label="Đang tải cuộc trò chuyện" />
        </div>
      }
    >
      <Conversation params={params} searchParams={searchParams} />
    </Suspense>
  );
}
