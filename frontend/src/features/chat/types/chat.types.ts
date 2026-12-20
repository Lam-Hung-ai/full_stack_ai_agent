import type { Message } from "@ag-ui/client";
import type * as Api from "@/generated/api/model";

export type Conversation = Api.ConversationResponse;
export type ConversationListItem = Api.ConversationListItem;
export type ConversationList = Api.ConversationListResponse;
export type ConversationUpdate = Api.ConversationUpdate;
export type ConversationSearch = Api.ConversationSearchResponse;
export type ConversationSearchItem = Api.ConversationSearchItem;
export type History = Api.HistoryResponse;
export type TurnRow = Api.TurnResponse;
export type TurnStatus = TurnRow["status"];
export type StopResult = Api.StopResponse;
export type Author = Api.Author;
export type Folder = Api.FolderResponse;
export type FolderList = Api.FolderListResponse;

/** Which chats a sidebar list shows. */
/** Order after pinned chats: newest activity or newest created. */
export type ConversationSort = "updated" | "created";

/** A sidebar list: pinned and recent hold the chats outside folders. */
export type ConversationFilter =
  | { kind: "pinned" }
  | { kind: "recent"; sort: ConversationSort }
  | { kind: "folder"; folderId: string }
  | { kind: "archived"; sort: ConversationSort };

/**
 * One SQL row as rendered: a user question or a whole assistant turn, whose
 * `content` is its AG-UI bundle. `live` marks the turn this tab is streaming.
 */
export type RowView = {
  id: string;
  role: TurnRow["role"];
  status: TurnStatus;
  content: Message[];
  siblingIds: string[];
  /** When the turn was saved; absent while this tab is still sending it. */
  createdAt?: string;
  /** Last change; for a finished turn, when it ended. */
  updatedAt?: string;
  /** An answer's working time, its runs summed (no pause for the user). */
  workSeconds?: number | null;
  /** Who sent the turn (for an answer: who asked for it); absent on a shared snapshot. */
  author?: Author;
  live?: boolean;
};

/** A turn this tab started and is streaming, drawn over the saved branch. */
export type LiveTurn = {
  /** Rows of the shown branch kept above the new turn. */
  kept: RowView[];
  /** The new question (send, edit); none for a regeneration or a resume. */
  question: RowView | null;
  /** Protocol id of the question being answered; the answer streams after it. */
  questionId: string;
  /** Resume: the paused row this turn continues; its content stays first. */
  continued: RowView | null;
  assistantId: string | null;
  status: TurnStatus;
  /** Followed from elsewhere (another member, another tab) rather than started here. */
  attached?: boolean;
};
