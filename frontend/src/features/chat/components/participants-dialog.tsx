"use client";

import { useState } from "react";
import { UserMinusIcon } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Command,
  CommandEmpty,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Spinner } from "@/components/ui/spinner";
import { ApiError } from "@/lib/api";
import {
  useOrganizationMembers,
  useParticipants,
  useSetParticipants,
} from "../hooks/use-participants";
import { MAX_INVITED, invitableMembers, invitedIds } from "../utils/participants";

const ERRORS: Record<string, string> = {
  invalid_participants:
    "Có người không còn là thành viên đang hoạt động của tổ chức, hoặc danh sách vượt quá 20 người.",
  personal_workspace: "Chat ở không gian cá nhân không chia sẻ chung được.",
};

function participantsError(error: unknown): string {
  if (error instanceof ApiError) {
    if (ERRORS[error.code]) return ERRORS[error.code];
    if (error.status === 403) return "Chỉ chủ cuộc trò chuyện mới thêm hoặc xóa người được.";
  }
  return "Đã có lỗi xảy ra. Vui lòng thử lại.";
}

/**
 * A live chat shared with members of its organization: everyone listed sees
 * the same chat and can keep chatting. Only the owner (`canManage`) adds and
 * removes people; the others see who is in it.
 */
export function ParticipantsDialog({
  conversationId,
  organizationId,
  canManage,
  onClose,
}: {
  conversationId: string;
  organizationId: string | null;
  canManage: boolean;
  onClose: () => void;
}) {
  const participants = useParticipants(conversationId);
  const update = useSetParticipants(conversationId);
  const list = participants.data?.data ?? [];
  const invited = invitedIds(list);

  return (
    <Dialog onOpenChange={(open) => !open && onClose()} open>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Chat chung</DialogTitle>
          <DialogDescription>
            {canManage
              ? "Thành viên được thêm cùng xem cuộc trò chuyện này và hỏi tiếp bằng quyền của chính họ."
              : "Chỉ chủ cuộc trò chuyện mới thêm hoặc bỏ người được."}
          </DialogDescription>
        </DialogHeader>
        {update.error && (
          <Alert variant="destructive">
            <AlertDescription>{participantsError(update.error)}</AlertDescription>
          </Alert>
        )}
        {canManage && (
          <MemberPicker
            disabled={update.isPending || invited.length >= MAX_INVITED}
            excluded={list.map((participant) => participant.user_id)}
            full={invited.length >= MAX_INVITED}
            onPick={(userId) => update.mutate([...invited, userId])}
            organizationId={organizationId}
          />
        )}
        <section aria-labelledby="participants-title" className="flex flex-col gap-2">
          <h3 className="font-medium text-sm" id="participants-title">
            Người tham gia
          </h3>
          {participants.isPending ? (
            <Spinner aria-label="Đang tải" />
          ) : participants.isError ? (
            <p className="text-destructive text-sm">{participantsError(participants.error)}</p>
          ) : (
            <ul aria-labelledby="participants-title" className="flex flex-col gap-1">
              {list.map((participant) => (
                <li
                  className="flex min-h-9 items-center gap-2 rounded-md px-2 text-sm"
                  key={participant.user_id}
                >
                  <span className="min-w-0 flex-1 truncate">{participant.display_name}</span>
                  {participant.is_owner ? (
                    <Badge variant="secondary">Chủ</Badge>
                  ) : (
                    canManage && (
                      <Button
                        aria-label={`Xóa quyền ${participant.display_name}`}
                        disabled={update.isPending}
                        onClick={() =>
                          update.mutate(invited.filter((id) => id !== participant.user_id))
                        }
                        size="sm"
                        variant="ghost"
                      >
                        <UserMinusIcon />
                        Xóa quyền
                      </Button>
                    )
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </DialogContent>
    </Dialog>
  );
}

/** Find an active member of the organization by name or email and add them. */
function MemberPicker({
  organizationId,
  excluded,
  disabled,
  full,
  onPick,
}: {
  organizationId: string | null;
  excluded: string[];
  disabled: boolean;
  full: boolean;
  onPick: (userId: string) => void;
}) {
  const members = useOrganizationMembers(organizationId);
  const [search, setSearch] = useState("");
  const candidates = invitableMembers(members.data ?? [], excluded);

  return (
    <div className="flex flex-col gap-1">
      <Command className="border" label="Thêm thành viên">
        <CommandInput
          aria-label="Thêm thành viên"
          disabled={disabled}
          onValueChange={setSearch}
          placeholder="Thêm thành viên theo tên hoặc email"
          value={search}
        />
        {/* Listed while typing: a list open on focus would close on the click that picks. */}
        {search.trim() && (
          <CommandList>
            <CommandEmpty>
              {members.isPending ? "Đang tải thành viên…" : "Không tìm thấy thành viên."}
            </CommandEmpty>
            {candidates.map((member) => (
              <CommandItem
                key={member.user_id}
                onSelect={() => {
                  setSearch("");
                  onPick(member.user_id);
                }}
                value={`${member.name} ${member.email} ${member.user_id}`}
              >
                <span className="truncate">{member.name}</span>
                <span className="ml-auto truncate text-muted-foreground text-xs">
                  {member.email}
                </span>
              </CommandItem>
            ))}
          </CommandList>
        )}
      </Command>
      {members.isError && (
        <p className="text-destructive text-xs">
          {members.error instanceof ApiError && members.error.status === 403
            ? "Bạn chưa có quyền xem danh sách thành viên của tổ chức."
            : "Không tải được danh sách thành viên."}
        </p>
      )}
      {full && (
        <p className="text-muted-foreground text-xs">Mỗi cuộc trò chuyện mời tối đa 20 người.</p>
      )}
    </div>
  );
}
