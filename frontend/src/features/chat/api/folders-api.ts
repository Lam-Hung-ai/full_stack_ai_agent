import {
  foldersCreateFolder,
  foldersDeleteFolder,
  foldersListFolders,
  foldersRenameFolder,
} from "@/generated/api/hooks/folders/folders";

export function listFolders(workspaceId: string, signal?: AbortSignal) {
  return foldersListFolders(workspaceId, { page: 1, page_size: 100 }, { signal });
}

export function createFolder(workspaceId: string, name: string) {
  return foldersCreateFolder(workspaceId, { name });
}

export function renameFolder(folderId: string, name: string) {
  return foldersRenameFolder(folderId, { name });
}

export function deleteFolder(folderId: string) {
  return foldersDeleteFolder(folderId);
}
