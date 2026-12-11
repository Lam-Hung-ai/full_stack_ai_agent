export { CurrentWorkspaceName, WorkspaceMenu } from "./components/workspace-menu";
export { useCurrentWorkspace, useSelectWorkspace, useWorkspaces } from "./hooks/use-workspaces";
// From the plain module, not through `use-workspaces` ("use client"): a server
// component imports this barrel and needs the value, not a client reference.
export { workspaceKeys } from "./utils/workspace-keys";
export type { Workspace, WorkspaceList } from "./types/workspace.types";
