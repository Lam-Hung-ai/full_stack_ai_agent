"use client";

import { CheckIcon, ShieldQuestionIcon, XIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  answerLines,
  questionsOf,
  type Interaction,
  type InteractionAnswer,
} from "../utils/interactions";
import { QuestionTitle } from "./question-fields";

/**
 * A question the agent asked, or a tool it wants to run, inside its answer.
 * A question is answered in the panel that replaces the composer
 * (`question-panel.tsx`), which shows it while this tab can answer
 * (`onAnswer`); here it only reads, with the answer once given. A
 * tool is allowed or refused here: `onAnswer` is given only while this tab can.
 * In a shared chat only the member who sent the turn answers it
 * (`answeredByOther` for everyone else).
 */
export function InteractionCard({
  interaction,
  draft,
  onAnswer,
  answeredByOther = false,
}: {
  interaction: Interaction;
  draft?: InteractionAnswer;
  onAnswer?: (answer: InteractionAnswer) => void;
  answeredByOther?: boolean;
}) {
  const waiting = interaction.status === "waiting" && !draft;
  const approval = interaction.kind === "tool_approval";
  // Asked once on screen: in the panel below while it is the reader's to answer.
  const inPanel = !approval && waiting && !!onAnswer && !answeredByOther;
  return (
    <div className="flex flex-col gap-2 rounded-lg border bg-muted/40 p-3 text-sm">
      {approval ? (
        <ApprovalBody interaction={interaction} />
      ) : (
        !inPanel && <AskedQuestions interaction={interaction} />
      )}
      {approval && waiting && onAnswer ? (
        <div className="flex gap-2">
          <Button onClick={() => onAnswer({ approved: true })} size="sm">
            <CheckIcon />
            Cho phép
          </Button>
          <Button onClick={() => onAnswer({ approved: false })} size="sm" variant="outline">
            <XIcon />
            Từ chối
          </Button>
        </div>
      ) : (
        <Outcome answeredByOther={answeredByOther} draft={draft} interaction={interaction} />
      )}
    </div>
  );
}

function ApprovalBody({ interaction }: { interaction: Interaction }) {
  const args = JSON.stringify(interaction.arguments ?? {}, null, 2);
  return (
    <>
      <p className="flex items-start gap-2 font-medium">
        <ShieldQuestionIcon className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
        Agent muốn dùng công cụ <code className="font-mono">{interaction.tool_name}</code>
      </p>
      {args !== "{}" && (
        <pre className="overflow-x-auto rounded-md bg-background p-2 font-mono text-xs">{args}</pre>
      )}
    </>
  );
}

function Outcome({
  interaction,
  draft,
  answeredByOther,
}: {
  interaction: Interaction;
  draft?: InteractionAnswer;
  answeredByOther: boolean;
}) {
  if (draft) return <p className="text-muted-foreground">Đã ghi nhận, đang chờ các câu trả lời còn lại.</p>;
  if (interaction.status === "cancelled") return <p className="text-muted-foreground">Đã huỷ.</p>;
  if (interaction.status === "waiting" && answeredByOther) {
    return <p className="text-muted-foreground">Chỉ người gửi lượt này mới trả lời được.</p>;
  }
  if (interaction.status === "waiting") {
    return <p className="text-muted-foreground">Đang chờ bạn trả lời ở khung bên dưới.</p>;
  }
  if (interaction.kind === "tool_approval") {
    const approved = (interaction.response as { approved?: boolean } | undefined)?.approved;
    return <p className="text-muted-foreground">{approved ? "Đã cho phép." : "Đã từ chối."}</p>;
  }
  return null;
}

/** The questions of a card with, once answered, what the user said to each. */
function AskedQuestions({ interaction }: { interaction: Interaction }) {
  const lines = interaction.status === "answered" ? answerLines(interaction) : [];
  return (
    <div className="flex flex-col gap-2">
      {questionsOf(interaction).map((item, index) => (
        <div className="flex flex-col gap-1" key={item.question}>
          <QuestionTitle item={item} />
          {lines[index] && (
            <p className="pl-6">
              <span className="text-muted-foreground">Bạn trả lời: </span>
              {lines[index]}
            </p>
          )}
        </div>
      ))}
    </div>
  );
}
