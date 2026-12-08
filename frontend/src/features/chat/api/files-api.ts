import {
  filesCompleteUpload,
  filesCreateUpload,
  filesDownloadFile,
} from "@/generated/api/hooks/files/files";
import type * as Api from "@/generated/api/model";

export type UploadCreate = Api.UploadCreate;
export type UploadResponse = Api.UploadResponse;
export type ChatFile = Api.FileResponse;
export type FileLink = Api.DownloadResponse;

export function createUpload(workspaceId: string, input: UploadCreate) {
  return filesCreateUpload(workspaceId, input);
}

export function completeUpload(workspaceId: string, fileId: string, input: UploadCreate) {
  return filesCompleteUpload(workspaceId, fileId, input);
}

export function getFileLink(conversationId: string, fileId: string, signal?: AbortSignal) {
  return filesDownloadFile(conversationId, fileId, { signal });
}
