import { allPages, MAX_PAGE_SIZE } from "@/lib/api";
import { workspacesListWorkspaces } from "@/generated/api/hooks/workspaces/workspaces";

/** Personal workspace plus every organization with an active membership. */
export function getWorkspaces(signal?: AbortSignal) {
  return allPages((page) =>
    workspacesListWorkspaces({ page, page_size: MAX_PAGE_SIZE }, { signal }),
  );
}
