import "server-only";
import { cache } from "react";
import { usersMe } from "@/generated/api/hooks/users/users";
import { workspacesListWorkspaces } from "@/generated/api/hooks/workspaces/workspaces";
import { allPages, MAX_PAGE_SIZE } from "@/lib/api";
import { serverAuthHeaders } from "@/lib/auth/server";
import type { WorkspaceList } from "@/features/workspaces/types/workspace.types";
import type { SessionResponse } from "./types/auth.types";

export type ServerSession = {
  /** In the shape of `POST /auth/session`, which the client's `useSession` holds. */
  session: SessionResponse;
  /** Every workspace of the user, as `useWorkspaces` holds them. */
  workspaces: WorkspaceList;
};

/**
 * The signed-in user and their workspaces, read once per request, or `null`
 * when there is no session or the access token has run out. Not an error: the
 * page then renders as it did before, and the browser opens the session.
 */
export const loadServerSession = cache(async (): Promise<ServerSession | null> => {
  const headers = await serverAuthHeaders();
  if (!headers) return null;
  try {
    const [user, workspaces] = await Promise.all([
      usersMe({ headers }),
      allPages((page) => workspacesListWorkspaces({ page, page_size: MAX_PAGE_SIZE }, { headers })),
    ]);
    return {
      session: {
        access_token: null,
        token_type: "bearer",
        // Nothing to renew: the browser holds the access token as a cookie.
        expires_in: 0,
        user,
        workspaces: workspaces.data,
      },
      workspaces,
    };
  } catch {
    return null;
  }
});
