import { cache, Suspense } from "react";
import type { Metadata } from "next";
import { dehydrate, HydrationBoundary, QueryClient } from "@tanstack/react-query";
import { Spinner } from "@/components/ui/spinner";
import { SharedChatScreen } from "@/features/shares";
import { getSharedConversation } from "@/features/shares/api/shares-api";
import { shareKey } from "@/features/shares/utils/share-key";

/**
 * The public version of the link, read on the server with no session, once per
 * request (the metadata and the page share it). A link that needs a signed-in
 * member answers 404 to this call: the page then renders as before and the
 * client asks again once it knows the session.
 */
const loadPublicShare = cache(async (token: string) => {
  try {
    return await getSharedConversation(token);
  } catch {
    return null;
  }
});

export async function generateMetadata({ params }: PageProps<"/s/[token]">): Promise<Metadata> {
  const { token } = await params;
  const shared = await loadPublicShare(token);
  return {
    title: shared?.title ?? "Cuộc trò chuyện được chia sẻ",
    // The token is the secret of the link: keep the page out of search results
    // and out of the Referer other sites receive.
    robots: { index: false, follow: false },
    referrer: "no-referrer",
  };
}

async function SharedChat({ params }: Pick<PageProps<"/s/[token]">, "params">) {
  const { token } = await params;
  const shared = await loadPublicShare(token);
  const queryClient = new QueryClient();
  if (shared) queryClient.setQueryData(shareKey(token, null), shared);
  return (
    <HydrationBoundary state={dehydrate(queryClient)}>
      <SharedChatScreen token={token} />
    </HydrationBoundary>
  );
}

export default function SharedChatPage({ params }: PageProps<"/s/[token]">) {
  return (
    <Suspense
      fallback={
        <div className="flex h-dvh items-center justify-center" aria-busy="true">
          <Spinner aria-label="Đang tải" />
        </div>
      }
    >
      <SharedChat params={params} />
    </Suspense>
  );
}
