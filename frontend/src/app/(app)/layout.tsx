import { Suspense } from "react";
import { dehydrate, HydrationBoundary, QueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/layout/app-shell";
import { ThemeMenu } from "@/components/layout/theme-menu";
import { Spinner } from "@/components/ui/spinner";
import { AuthGate, UserMenu } from "@/features/auth";
import { loadServerSession } from "@/features/auth/server";
import { sessionKey } from "@/features/auth/utils/session-key";
import { ConversationSidebar, ExportChatsMenuItem } from "@/features/chat";
import { OrganizationMenuItems } from "@/features/organizations";
import { CurrentWorkspaceName, WorkspaceMenu } from "@/features/workspaces";
import { workspaceKeys } from "@/features/workspaces/utils/workspace-keys";

/**
 * With a valid session cookie the server already knows the user and their
 * workspaces: it seeds the client's cache with them, so the app shell renders
 * in the first HTML and the browser does not call `POST /auth/session`. With no
 * cookie, or one that has run out, nothing is seeded and `AuthGate` opens the
 * session in the browser as before.
 */
async function SessionBoundary({ children }: { children: React.ReactNode }) {
  const loaded = await loadServerSession();
  const queryClient = new QueryClient();
  if (loaded) {
    queryClient.setQueryData(sessionKey, loaded.session);
    queryClient.setQueryData(workspaceKeys.all, loaded.workspaces);
  }
  return <HydrationBoundary state={dehydrate(queryClient)}>{children}</HydrationBoundary>;
}

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    <Suspense
      fallback={
        <div className="flex h-dvh items-center justify-center" aria-busy="true">
          <Spinner aria-label="Đang tải phiên đăng nhập" />
        </div>
      }
    >
      <SessionBoundary>
        <AuthGate>
          <AppShell
            brand="Agent Chat"
            footer={
              <UserMenu subtitle={<CurrentWorkspaceName />}>
                <ThemeMenu />
                <WorkspaceMenu
                  actions={
                    <>
                      <OrganizationMenuItems />
                      <ExportChatsMenuItem />
                    </>
                  }
                />
              </UserMenu>
            }
            sidebar={<ConversationSidebar />}
          >
            {children}
          </AppShell>
        </AuthGate>
      </SessionBoundary>
    </Suspense>
  );
}
